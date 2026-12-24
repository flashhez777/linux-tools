#!/usr/bin/env bash
# FLASH_GFN_CONTROLLER_BRIDGE_INSTALLER_V1
set -Eeuo pipefail

RAW_BASE="https://raw.githubusercontent.com/flashhez777/linux-tools/main"
INSTALL_DIR="/usr/local/lib/flash-geforce-now-kali"
BRIDGE_FILE="$INSTALL_DIR/flash_gfn_controller_bridge.py"
SERVICE_FILE="/etc/systemd/system/flash-geforce-now-controller-bridge.service"
MODULES_FILE="/etc/modules-load.d/flash-geforce-now-controller-bridge.conf"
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
Install the optional FLASH controller bridge. Run as your normal desktop user:
  curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-geforce-now-controller-bridge.sh | bash
Uninstall:
  curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-geforce-now-controller-bridge.sh | bash -s -- --uninstall
The system service uses a root-only evdev/uinput bridge. It exclusively grabs only
joystick-class devices and re-emits them as virtual Xbox-compatible controllers.
HELP
        exit 0 ;;
    *) fail "Unknown option: $1" ;;
esac

[ "$(id -u)" -ne 0 ] || fail "Run as your normal desktop user, not with sudo."
command -v sudo >/dev/null 2>&1 || fail "sudo is required."
sudo -v || fail "Administrator authorization was not granted."

if [ "$UNINSTALL" -eq 1 ]; then
    sudo systemctl disable --now flash-geforce-now-controller-bridge.service >/dev/null 2>&1 || true
    sudo rm -f -- "$SERVICE_FILE" "$BRIDGE_FILE" "$MODULES_FILE"
    sudo systemctl daemon-reload
    log "Controller bridge service removed. python3-evdev was left installed as a shared system package; the uinput module was not unloaded."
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
curl --fail --location --silent --show-error --retry 3 --connect-timeout 15 --max-time 180 --proto '=https' --tlsv1.2 "$RAW_BASE/flash_gfn_controller_bridge.py" -o "$BRIDGE_TMP"
curl --fail --location --silent --show-error --retry 3 --connect-timeout 15 --max-time 60 --proto '=https' --tlsv1.2 "$RAW_BASE/systemd/flash-geforce-now-controller-bridge.service" -o "$SERVICE_TMP"
[ -s "$BRIDGE_TMP" ] || fail "Controller bridge source download is empty."
[ -s "$SERVICE_TMP" ] || fail "Controller bridge service download is empty."
grep -Fq '# FLASH_GFN_CONTROLLER_BRIDGE_V1' "$BRIDGE_TMP" || fail "Bridge source identity marker missing."
grep -Fq 'FLASH_GFN_CONTROLLER_BRIDGE_SERVICE_V1' "$SERVICE_TMP" || fail "Service identity marker missing."
python3 -m py_compile "$BRIDGE_TMP" || fail "Bridge source failed Python syntax validation."

if ! python3 -c 'import evdev' >/dev/null 2>&1; then
    log "Installing python3-evdev."
    sudo env DEBIAN_FRONTEND=noninteractive apt-get update || fail "APT update failed."
    sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends python3-evdev || fail "Could not install python3-evdev."
fi

sudo install -d -o root -g root -m 0755 "$INSTALL_DIR"
sudo install -o root -g root -m 0755 "$BRIDGE_TMP" "$BRIDGE_FILE"
sudo install -o root -g root -m 0644 "$SERVICE_TMP" "$SERVICE_FILE"
printf 'uinput\n' | sudo tee "$MODULES_FILE" >/dev/null
sudo modprobe uinput || fail "Could not load kernel uinput. Check that the kernel provides CONFIG_INPUT_UINPUT."
sudo systemctl daemon-reload
sudo systemctl enable --now flash-geforce-now-controller-bridge.service || fail "Could not enable/start the controller bridge."
systemctl is-active --quiet flash-geforce-now-controller-bridge.service || fail "Controller bridge service did not become active; inspect: systemctl status flash-geforce-now-controller-bridge.service"

log "Controller bridge is active. It only forwards joystick-class evdev devices."
log "Physical gamepads are grabbed exclusively while the service is active and re-presented as virtual Xbox-compatible devices."
log "Stop/remove it with: bash install-flash-geforce-now-controller-bridge.sh --uninstall"
