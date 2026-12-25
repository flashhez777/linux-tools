#!/usr/bin/env bash
# FLASH_GFN_CONTROLLER_BRIDGE_INSTALLER_V1
set -Eeuo pipefail

RAW_BASE="https://raw.githubusercontent.com/flashhez777/linux-tools/main"
INSTALL_DIR="/usr/local/lib/flash-geforce-now-kali"
BRIDGE_FILE="$INSTALL_DIR/flash_gfn_controller_bridge.py"
SERVICE_FILE="/etc/systemd/system/flash-geforce-now-controller-bridge.service"
MODULES_FILE="/etc/modules-load.d/flash-geforce-now-controller-bridge.conf"
UDEV_RULE_FILE="/etc/udev/rules.d/72-flash-geforce-now-controller-bridge.rules"
PROFILE_CONFIG_DIR="/etc/flash-geforce-now-controller-bridge"
PROFILE_CONFIG_FILE="$PROFILE_CONFIG_DIR/profiles.json"
UNINSTALL=0
TMP_DIR=""

log() { printf '[FLASH][GAMEPAD][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][GAMEPAD][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH][GAMEPAD][ERROR] %s\n' "$*" >&2; exit 1; }
cleanup() { if [ -n "$TMP_DIR" ] && [ -d "$TMP_DIR" ]; then rm -rf -- "$TMP_DIR"; fi; }
trap cleanup EXIT

case "${1:-}" in
    "") ;;
    --uninstall) UNINSTALL=1 ;;
    --help|-h)
        cat <<'HELP'
Install the FLASH controller bridge. Run as your normal desktop user:
  curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-geforce-now-controller-bridge.sh | bash
Uninstall:
  curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-geforce-now-controller-bridge.sh | bash -s -- --uninstall
The system service uses a root-only evdev/uinput bridge. It exclusively grabs only
Linux gamepad/legacy joystick event nodes, normalizes axes and re-emits them as canonical Xbox-compatible virtual gamepads.
HELP
        exit 0 ;;
    *) fail "Unknown option: $1" ;;
esac

[ "$(id -u)" -ne 0 ] || fail "Run as your normal desktop user, not with sudo."
for cmd in sudo curl apt-get systemctl udevadm; do
    command -v "$cmd" >/dev/null 2>&1 || fail "$cmd is required for the controller bridge."
done
sudo -v || fail "Administrator authorization was not granted."

if [ "$UNINSTALL" -eq 1 ]; then
    sudo systemctl disable --now flash-geforce-now-controller-bridge.service >/dev/null 2>&1 || true
    sudo rm -f -- "$SERVICE_FILE" "$BRIDGE_FILE" "$MODULES_FILE" "$UDEV_RULE_FILE"
    sudo systemctl daemon-reload
    sudo udevadm control --reload-rules || warn "Could not reload udev rules after removing the bridge ACL rule."
    sudo udevadm trigger --subsystem-match=input >/dev/null 2>&1 || true
    log "Controller bridge service and its virtual-device ACL rule removed."
    log "Per-controller profiles were preserved at $PROFILE_CONFIG_FILE; python3-evdev remains as a shared package and uinput was not unloaded."
    exit 0
fi

[ -r /etc/os-release ] || fail "Cannot identify the operating system."
# shellcheck disable=SC1091
. /etc/os-release
case "$ID $ID_LIKE" in
    *kali*|*debian*|*ubuntu*) ;;
    *) fail "Kali/Debian-family distribution required; detected $PRETTY_NAME." ;;
esac

TMP_DIR="$(mktemp -d)"
BRIDGE_TMP="$TMP_DIR/flash_gfn_controller_bridge.py"
SERVICE_TMP="$TMP_DIR/flash-geforce-now-controller-bridge.service"
UDEV_RULE_TMP="$TMP_DIR/72-flash-geforce-now-controller-bridge.rules"
PROFILE_CONFIG_TMP="$TMP_DIR/profiles.json"
curl --fail --location --silent --show-error --retry 3 --connect-timeout 15 --max-time 180 --proto '=https' --tlsv1.2 "$RAW_BASE/flash_gfn_controller_bridge.py" -o "$BRIDGE_TMP"
curl --fail --location --silent --show-error --retry 3 --connect-timeout 15 --max-time 60 --proto '=https' --tlsv1.2 "$RAW_BASE/systemd/flash-geforce-now-controller-bridge.service" -o "$SERVICE_TMP"
curl --fail --location --silent --show-error --retry 3 --connect-timeout 15 --max-time 60 --proto '=https' --tlsv1.2 "$RAW_BASE/udev/72-flash-geforce-now-controller-bridge.rules" -o "$UDEV_RULE_TMP"
curl --fail --location --silent --show-error --retry 3 --connect-timeout 15 --max-time 60 --proto '=https' --tlsv1.2 "$RAW_BASE/config/flash-gfn-controller-profiles.json" -o "$PROFILE_CONFIG_TMP"
[ -s "$BRIDGE_TMP" ] || fail "Controller bridge source download is empty."
[ -s "$SERVICE_TMP" ] || fail "Controller bridge service download is empty."
[ -s "$UDEV_RULE_TMP" ] || fail "Controller bridge udev rule download is empty."
[ -s "$PROFILE_CONFIG_TMP" ] || fail "Controller profile template download is empty."
grep -Fq '# FLASH_GFN_CONTROLLER_BRIDGE_V1' "$BRIDGE_TMP" || fail "Bridge source identity marker missing."
grep -Fq 'FLASH_GFN_CONTROLLER_BRIDGE_SERVICE_V1' "$SERVICE_TMP" || fail "Service identity marker missing."
grep -Fq '# FLASH_GFN_CONTROLLER_BRIDGE_UDEV_V1' "$UDEV_RULE_TMP" || fail "Controller bridge udev rule identity marker missing."
grep -Fq '"version": 1' "$PROFILE_CONFIG_TMP" || fail "Controller profile template identity/version marker missing."

MISSING=""
add_missing() {
    case " $MISSING " in
        *" $1 "*) ;;
        *) MISSING="${MISSING:+$MISSING }$1" ;;
    esac
}
SYSTEM_PYTHON3="/usr/bin/python3"
if [ ! -x "$SYSTEM_PYTHON3" ]; then
    add_missing python3
    add_missing python3-evdev
elif ! "$SYSTEM_PYTHON3" -c 'import evdev' >/dev/null 2>&1; then
    add_missing python3-evdev
fi
command -v modprobe >/dev/null 2>&1 || add_missing kmod
if [ -n "$MISSING" ]; then
    log "Installing controller bridge dependencies: $MISSING"
    sudo env DEBIAN_FRONTEND=noninteractive apt-get update || fail "APT update failed."
    # MISSING contains only the fixed Debian package names above.
    # shellcheck disable=SC2086
    sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends $MISSING || fail "Controller bridge dependency installation failed."
fi
[ -x "$SYSTEM_PYTHON3" ] || fail "/usr/bin/python3 is still unavailable after dependency installation."
"$SYSTEM_PYTHON3" -c 'import evdev' >/dev/null 2>&1 || fail "python3-evdev could not be imported by /usr/bin/python3 after installation."
"$SYSTEM_PYTHON3" -m py_compile "$BRIDGE_TMP" || fail "Bridge source failed Python syntax validation."
"$SYSTEM_PYTHON3" -c 'import json,sys; d=json.load(open(sys.argv[1], encoding="utf-8")); assert d.get("version")==1 and isinstance(d.get("controllers"), dict)' "$PROFILE_CONFIG_TMP" || fail "Downloaded controller profile template is invalid."
command -v modprobe >/dev/null 2>&1 || fail "modprobe is missing; install the Kali kmod package."

sudo install -d -o root -g root -m 0755 "$INSTALL_DIR" "$PROFILE_CONFIG_DIR" /etc/udev/rules.d
[ ! -L "$PROFILE_CONFIG_FILE" ] || fail "Controller profile config is a symbolic link; refusing to overwrite it."
sudo install -o root -g root -m 0755 "$BRIDGE_TMP" "$BRIDGE_FILE"
sudo install -o root -g root -m 0644 "$SERVICE_TMP" "$SERVICE_FILE"
sudo install -o root -g root -m 0644 "$UDEV_RULE_TMP" "$UDEV_RULE_FILE"
if ! sudo test -e "$PROFILE_CONFIG_FILE"; then
    sudo install -o root -g root -m 0644 "$PROFILE_CONFIG_TMP" "$PROFILE_CONFIG_FILE"
else
    log "Preserving existing per-controller profile overrides at $PROFILE_CONFIG_FILE."
fi
"$SYSTEM_PYTHON3" - "$BRIDGE_TMP" "$PROFILE_CONFIG_FILE" <<'PY'
import importlib.util
import sys
spec = importlib.util.spec_from_file_location("flash_gfn_controller_bridge_validate", sys.argv[1])
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)
module.load_profile_config(sys.argv[2])
PY
printf 'uinput\n' | sudo tee "$MODULES_FILE" >/dev/null
sudo modprobe uinput || fail "Could not load kernel uinput. Check that the kernel provides CONFIG_INPUT_UINPUT."
sudo udevadm control --reload-rules || fail "Could not reload udev rules."
sudo udevadm trigger --subsystem-match=input >/dev/null 2>&1 || warn "Could not trigger input udev rules; new devices will receive them when created."
sudo systemctl daemon-reload
sudo systemctl enable --now flash-geforce-now-controller-bridge.service || fail "Could not enable/start the controller bridge."
sudo systemctl restart flash-geforce-now-controller-bridge.service || fail "Could not restart the controller bridge after updating its files."
systemctl is-active --quiet flash-geforce-now-controller-bridge.service || fail "Controller bridge service did not become active; inspect: systemctl status flash-geforce-now-controller-bridge.service"

log "Controller bridge is active. Xbox 360/xpad, DualShock 4 and DualSense devices receive hardware-specific canonical input profiles."
log "Per-controller remaps, axis inversion and deadzone overrides are read from $PROFILE_CONFIG_FILE. The installer preserves this file across upgrades and uninstall."
log "FLASH's virtual Xbox 360-compatible device receives an active-session udev ACL; no broad input-group membership is required."
log "Input state is primed at bridge startup and re-synchronized after evdev SYN_DROPPED events."
log "Stop/remove it with: bash install-flash-geforce-now-controller-bridge.sh --uninstall"
