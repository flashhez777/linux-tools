#!/usr/bin/env bash
# FLASH_WINDOWS_GAMING_KALI_INSTALLER_V1
set -Eeuo pipefail

RAW_BASE="https://raw.githubusercontent.com/flashhez777/linux-tools/main"
APP_ID="flash-windows-gaming-kali"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
STATE_DIR="$DATA_HOME/$APP_ID"
APP_FILE="$STATE_DIR/flash-windows-gaming-kali.py"
BIN_DIR="$HOME/.local/bin"
BIN_FILE="$BIN_DIR/flash-windows-gaming-kali"
APPS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
MENU_FILE="$APPS_DIR/flash-windows-gaming-kali.desktop"
DESKTOP_DIR="$HOME/Desktop"
DESKTOP_FILE="$DESKTOP_DIR/FLASH Windows Gaming.desktop"
UNINSTALL=0
PURGE_PREFIX=0
NO_I386=0
TEMP_DIR=""

log() { printf '[FLASH][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }
cleanup() { if [ -n "$TEMP_DIR" ] && [ -d "$TEMP_DIR" ]; then rm -rf -- "$TEMP_DIR"; fi; }
trap cleanup EXIT

usage() {
cat <<'HELP'
FLASH // Windows Gaming Compatibility for Kali Linux

Run as your normal desktop user (never with sudo):
  curl -fsSL --retry 3 --proto '=https' --tlsv1.2 \
    https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-windows-gaming-kali.sh | bash

Options:
  --no-i386       Do not add Debian's i386 package architecture for 32-bit game support.
  --uninstall     Remove the FLASH launcher and application files; preserve Wine prefixes.
  --purge-prefix  With --uninstall, also delete the FLASH-managed Wine prefixes and games.
  --help          Show this help.

Wine/Proton are user-mode compatibility layers, not a Windows NT kernel emulator.
This installer never installs Windows kernel drivers or replaces the Linux kernel.
HELP
}

while [ "$#" -gt 0 ]; do
    case "$1" in
        --uninstall) UNINSTALL=1 ;;
        --purge-prefix) PURGE_PREFIX=1 ;;
        --no-i386) NO_I386=1 ;;
        --help|-h) usage; exit 0 ;;
        *) fail "Unknown option: $1" ;;
    esac
    shift
done
[ "$UNINSTALL" -eq 1 ] || [ "$PURGE_PREFIX" -eq 0 ] || fail "--purge-prefix requires --uninstall."
[ "$(id -u)" -ne 0 ] || fail "Run as your normal desktop user, not with sudo."
[ -r /etc/os-release ] || fail "Cannot identify the operating system."
# shellcheck disable=SC1091
. /etc/os-release
case "${ID:-} ${ID_LIKE:-}" in
    kali\ *|kali|*debian*) ;;
    *) fail "Kali Linux or a Debian-family derivative is required. Detected: ${PRETTY_NAME:-unknown}" ;;
esac
[ "$(uname -m)" = "x86_64" ] || [ "$(uname -m)" = "amd64" ] || fail "This x86 Windows gaming profile currently requires an x86_64 Kali host. ARM64 is not silently treated as x86_64."
for cmd in curl install mktemp python3; do command -v "$cmd" >/dev/null 2>&1 || fail "$cmd is required."; done

if [ "$UNINSTALL" -eq 1 ]; then
    [ ! -L "$STATE_DIR" ] || fail "Application data directory is a symbolic link; refusing removal."
    [ ! -L "$BIN_FILE" ] || fail "Launcher is a symbolic link; refusing removal."
    [ ! -L "$MENU_FILE" ] || fail "Menu entry is a symbolic link; refusing removal."
    [ ! -L "$DESKTOP_FILE" ] || fail "Desktop shortcut is a symbolic link; refusing removal."
    if [ -f "$MENU_FILE" ] && grep -Fq 'X-FLASH-WindowsGaming-Managed=true' "$MENU_FILE"; then rm -f -- "$MENU_FILE"; fi
    if [ -f "$DESKTOP_FILE" ] && grep -Fq 'X-FLASH-WindowsGaming-Managed=true' "$DESKTOP_FILE"; then rm -f -- "$DESKTOP_FILE"; fi
    if [ -f "$APP_FILE" ] && grep -Fq '# FLASH_WINDOWS_GAMING_KALI_V1' "$APP_FILE"; then
        if [ "$PURGE_PREFIX" -eq 1 ]; then
            [ ! -L "$STATE_DIR/prefixes" ] || fail "Prefix directory is a symbolic link; refusing purge."
            rm -rf -- "$STATE_DIR/prefixes"
        fi
        rm -f -- "$APP_FILE"
        rmdir --ignore-fail-on-non-empty "$STATE_DIR" 2>/dev/null || true
    fi
    if [ -f "$BIN_FILE" ] && grep -Fq 'flash-windows-gaming-kali.py' "$BIN_FILE"; then rm -f -- "$BIN_FILE"; fi
    log "FLASH launcher removed. Installed system packages and i386 architecture were left intact."
    [ "$PURGE_PREFIX" -eq 1 ] || log "Wine prefixes and installed games were preserved."
    exit 0
fi

[ ! -e "$APP_FILE" ] || grep -Fq '# FLASH_WINDOWS_GAMING_KALI_V1' "$APP_FILE" || fail "Existing application file is not FLASH-managed; refusing to overwrite it."
[ ! -e "$BIN_FILE" ] || grep -Fq 'flash-windows-gaming-kali.py' "$BIN_FILE" || fail "Existing launcher is not FLASH-managed; refusing to overwrite it."

# i386 is used by many 32-bit Windows games and Wine components on amd64.
sudo -v || fail "Administrator authorization was not granted."
if [ "$NO_I386" -eq 0 ] && ! dpkg --print-foreign-architectures | grep -qx i386; then
    log "Enabling Debian i386 package architecture for 32-bit Windows game dependencies."
    sudo dpkg --add-architecture i386 || fail "Could not add i386 architecture."
fi
# Refresh package metadata after enabling i386 and before checking candidates.
sudo env DEBIAN_FRONTEND=noninteractive apt-get update || fail "APT update failed."

package_candidate() {
    local package="$1"
    apt-cache policy "$package" 2>/dev/null | awk '/Candidate:/ { if ($2 != "(none)") found=1 } END { exit !found }'
}
PACKAGES=(wine wine64 winetricks cabextract p7zip-full gamemode mangohud gamescope \
          steam-installer lutris steam-devices joystick evtest usbutils bluez libhidapi-hidraw0 \
          libhidapi-libusb0 libsdl2-2.0-0 libvulkan1 vulkan-tools \
          mesa-vulkan-drivers mesa-utils python3-evdev)
if [ "$NO_I386" -eq 0 ]; then
    PACKAGES+=(wine32:i386 libvulkan1:i386 mesa-vulkan-drivers:i386 libgl1:i386)
fi
AVAILABLE=()
for package in "${PACKAGES[@]}"; do
    if package_candidate "$package"; then AVAILABLE+=("$package"); else warn "APT has no candidate for optional package: $package"; fi
done
package_candidate wine || fail "No Wine package candidate exists in the configured APT repositories. Check Kali repository configuration."
if [ "${#AVAILABLE[@]}" -gt 0 ]; then
    sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "${AVAILABLE[@]}" || fail "Dependency installation failed."
fi

TEMP_DIR="$(mktemp -d)"
DOWNLOADED="$TEMP_DIR/flash-windows-gaming-kali.py"
curl --fail --location --silent --show-error --retry 3 --retry-delay 2 \
    --connect-timeout 15 --max-time 180 --proto '=https' --tlsv1.2 \
    "$RAW_BASE/flash-windows-gaming-kali.py" -o "$DOWNLOADED"
[ -s "$DOWNLOADED" ] || fail "Downloaded application is empty."
grep -Fq '# FLASH_WINDOWS_GAMING_KALI_V1' "$DOWNLOADED" || fail "Application identity marker missing."
python3 -m py_compile "$DOWNLOADED" || fail "Python syntax validation failed."
install -d -m 0755 "$STATE_DIR" "$BIN_DIR" "$APPS_DIR"
install -m 0755 "$DOWNLOADED" "$APP_FILE"
printf '#!/usr/bin/env bash\nexec /usr/bin/python3 "%s" "$@"\n' "$APP_FILE" > "$BIN_FILE"
chmod 0755 "$BIN_FILE"

cat > "$MENU_FILE" <<EOF
[Desktop Entry]
Type=Application
Name=FLASH Windows Gaming Compatibility
Comment=Wine game launcher, Vulkan diagnostics and USB/Bluetooth HID device report
Exec="$BIN_FILE" status
TryExec=$BIN_FILE
Icon=applications-games
Terminal=true
Categories=Game;Utility;
X-FLASH-WindowsGaming-Managed=true
EOF
chmod 0644 "$MENU_FILE"
if command -v xdg-user-dir >/dev/null 2>&1; then
    FOUND_DESKTOP="$(xdg-user-dir DESKTOP 2>/dev/null || true)"
    [ -z "$FOUND_DESKTOP" ] || DESKTOP_DIR="$FOUND_DESKTOP"
fi
mkdir -p -- "$DESKTOP_DIR"
install -m 0644 "$MENU_FILE" "$DESKTOP_FILE"

log "Core Wine and Linux HID/SDL diagnostics are installed."
log "Creating the per-user, 64-bit default Wine prefix and configuring DXVK/VKD3D where available."
if "$BIN_FILE" init; then
    log "Default Wine prefix initialization completed."
else
    warn "Wine prefix initialization did not complete. Run: $BIN_FILE init"
fi
log "Performance tools are applied per launch only; no global CPU/GPU clocks or thermal protections were changed."
log "Controller report: $BIN_FILE controllers"
log "Launch: $BIN_FILE run --performance --mangohud -- /absolute/path/to/game.exe"
log "Steam/Proton and Lutris are installed when Kali APT exposes packages for them; Proton runtimes are selected inside Steam."
log "Kernel-mode Windows drivers and kernel anti-cheat are not supported by Wine/Proton."
