#!/usr/bin/env bash
# FLASH_WINDOWS_GAMING_KALI_INSTALLER_V1
set -Eeuo pipefail

RAW_BASE="https://raw.githubusercontent.com/flashhez777/linux-tools/main"
APP_ID="flash-windows-gaming-kali"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
STATE_DIR="$DATA_HOME/$APP_ID"
APP_FILE="$STATE_DIR/flash-windows-gaming-kali.py"
UI_FILE="$STATE_DIR/flash-windows-gaming-kali-ui.py"
BIN_DIR="$HOME/.local/bin"
BIN_FILE="$BIN_DIR/flash-windows-gaming-kali"
UI_BIN_FILE="$BIN_DIR/flash-windows-gaming-kali-ui"
APPS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
MENU_FILE="$APPS_DIR/flash-windows-gaming-kali.desktop"
DESKTOP_DIR="$HOME/Desktop"
DESKTOP_FILE="$DESKTOP_DIR/FLASH Windows Gaming.desktop"
UNINSTALL=0
PURGE_PREFIX=0
NO_I386=0
NO_AUTO_UPDATE=0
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
  --no-auto-update Disable the weekly FLASH core/UI update timer.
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
        --no-auto-update) NO_AUTO_UPDATE=1 ;;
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
    [ ! -L "$UI_BIN_FILE" ] || fail "UI launcher is a symbolic link; refusing removal."
    [ ! -L "$UI_FILE" ] || fail "UI file is a symbolic link; refusing removal."
    [ ! -L "$MENU_FILE" ] || fail "Menu entry is a symbolic link; refusing removal."
    [ ! -L "$DESKTOP_FILE" ] || fail "Desktop shortcut is a symbolic link; refusing removal."
    if [ -f "$MENU_FILE" ] && grep -Fq 'X-FLASH-WindowsGaming-Managed=true' "$MENU_FILE"; then rm -f -- "$MENU_FILE"; fi
    if [ -f "$DESKTOP_FILE" ] && grep -Fq 'X-FLASH-WindowsGaming-Managed=true' "$DESKTOP_FILE"; then rm -f -- "$DESKTOP_FILE"; fi
    USER_UNIT_DIR="$HOME/.config/systemd/user"
    for unit in flash-windows-gaming-kali-update.service flash-windows-gaming-kali-update.timer; do
        if [ -f "$USER_UNIT_DIR/$unit" ] && grep -Fq "FLASH_WINDOWS_GAMING_KALI_AUTO_UPDATE_V1" "$USER_UNIT_DIR/$unit"; then
            if command -v systemctl >/dev/null 2>&1; then systemctl --user disable --now "$unit" >/dev/null 2>&1 || true; fi
            rm -f -- "$USER_UNIT_DIR/$unit"
        fi
    done
    if [ -f "$APP_FILE" ] && grep -Fq '# FLASH_WINDOWS_GAMING_KALI_V1' "$APP_FILE"; then
        if [ "$PURGE_PREFIX" -eq 1 ]; then
            [ ! -L "$STATE_DIR/prefixes" ] || fail "Prefix directory is a symbolic link; refusing purge."
            rm -rf -- "$STATE_DIR/prefixes"
        fi
        rm -f -- "$APP_FILE" "$UI_FILE"
        rmdir --ignore-fail-on-non-empty "$STATE_DIR" 2>/dev/null || true
    fi
    if [ -f "$BIN_FILE" ] && grep -Fq 'flash-windows-gaming-kali.py' "$BIN_FILE"; then rm -f -- "$BIN_FILE"; fi
    if [ -f "$UI_BIN_FILE" ] && grep -Fq 'flash-windows-gaming-kali-ui.py' "$UI_BIN_FILE"; then rm -f -- "$UI_BIN_FILE"; fi
    log "FLASH launcher removed. Installed system packages and i386 architecture were left intact."
    [ "$PURGE_PREFIX" -eq 1 ] || log "Wine prefixes and installed games were preserved."
    exit 0
fi

[ ! -e "$APP_FILE" ] || grep -Fq '# FLASH_WINDOWS_GAMING_KALI_V1' "$APP_FILE" || fail "Existing application file is not FLASH-managed; refusing to overwrite it."
[ ! -e "$UI_FILE" ] || grep -Fq '# FLASH_WINDOWS_GAMING_KALI_UI_V1' "$UI_FILE" || fail "Existing UI file is not FLASH-managed; refusing to overwrite it."
[ ! -e "$BIN_FILE" ] || grep -Fq 'flash-windows-gaming-kali.py' "$BIN_FILE" || fail "Existing launcher is not FLASH-managed; refusing to overwrite it."
[ ! -e "$UI_BIN_FILE" ] || grep -Fq 'flash-windows-gaming-kali-ui.py' "$UI_BIN_FILE" || fail "Existing UI launcher is not FLASH-managed; refusing to overwrite it."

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
PACKAGES=(python3-tk wine wine64 winetricks cabextract p7zip-full gamemode mangohud gamescope \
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
DOWNLOADED_UI="$TEMP_DIR/flash-windows-gaming-kali-ui.py"
curl --fail --location --silent --show-error --retry 3 --retry-delay 2 \
    --connect-timeout 15 --max-time 180 --proto '=https' --tlsv1.2 \
    "$RAW_BASE/flash-windows-gaming-kali-ui.py" -o "$DOWNLOADED_UI"
[ -s "$DOWNLOADED" ] || fail "Downloaded application is empty."
[ -s "$DOWNLOADED_UI" ] || fail "Downloaded UI application is empty."
grep -Fq '# FLASH_WINDOWS_GAMING_KALI_V1' "$DOWNLOADED" || fail "Application identity marker missing."
grep -Fq '# FLASH_WINDOWS_GAMING_KALI_UI_V1' "$DOWNLOADED_UI" || fail "UI identity marker missing."
python3 -m py_compile "$DOWNLOADED" "$DOWNLOADED_UI" || fail "Python syntax validation failed."
install -d -m 0755 "$STATE_DIR" "$BIN_DIR" "$APPS_DIR"
install -m 0755 "$DOWNLOADED" "$APP_FILE"
install -m 0755 "$DOWNLOADED_UI" "$UI_FILE"
printf '#!/usr/bin/env bash\nexec /usr/bin/python3 "%s" "$@"\n' "$APP_FILE" > "$BIN_FILE"
chmod 0755 "$BIN_FILE"
cat > "$UI_BIN_FILE" <<EOF
#!/usr/bin/env bash
STATE_HOME="\${XDG_STATE_HOME:-\$HOME/.local/state}"
LOG_DIR="\$STATE_HOME/flash-windows-gaming-kali"
LOG_FILE="\$LOG_DIR/ui-startup.log"
mkdir -p -- "\$LOG_DIR" 2>/dev/null || true
if /usr/bin/python3 "$UI_FILE" "\$@" >> "\$LOG_FILE" 2>&1; then
    STATUS=0
else
    STATUS=\$?
fi
if [ "\$STATUS" -ne 0 ]; then
    if command -v notify-send >/dev/null 2>&1; then
        notify-send "FLASH Gaming UI failed to start" "See \$LOG_FILE" >/dev/null 2>&1 || true
    fi
fi
exit "\$STATUS"
EOF
chmod 0755 "$UI_BIN_FILE"

cat > "$MENU_FILE" <<EOF
[Desktop Entry]
Type=Application
Name=FLASH Windows Gaming
Comment=Windows 11-inspired gaming compatibility, DirectX and HID manager
Exec="$UI_BIN_FILE"
TryExec=$UI_BIN_FILE
Icon=applications-games
Terminal=false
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
log "Installing the weekly user-level FLASH auto-update timer."
if [ "$NO_AUTO_UPDATE" -eq 0 ] && command -v systemctl >/dev/null 2>&1; then
    USER_UNIT_DIR="$HOME/.config/systemd/user"
    install -d -m 0755 "$USER_UNIT_DIR"
    SERVICE_FILE="$USER_UNIT_DIR/flash-windows-gaming-kali-update.service"
    TIMER_FILE="$USER_UNIT_DIR/flash-windows-gaming-kali-update.timer"
    for file in "$SERVICE_FILE" "$TIMER_FILE"; do
        [ ! -e "$file" ] || grep -Fq "FLASH_WINDOWS_GAMING_KALI_AUTO_UPDATE_V1" "$file" || fail "Existing non-FLASH unit found at $file; refusing overwrite."
    done
    cat > "$SERVICE_FILE" <<EOF
# FLASH_WINDOWS_GAMING_KALI_AUTO_UPDATE_V1
[Unit]
Description=FLASH Windows Gaming core and UI updater

[Service]
Type=oneshot
ExecStart=$BIN_FILE update --apply
EOF
    cat > "$TIMER_FILE" <<'EOF'
# FLASH_WINDOWS_GAMING_KALI_AUTO_UPDATE_V1
[Unit]
Description=Weekly FLASH Windows Gaming update check

[Timer]
OnCalendar=weekly
RandomizedDelaySec=1h
Persistent=true
Unit=flash-windows-gaming-kali-update.service

[Install]
WantedBy=timers.target
EOF
    chmod 0644 "$SERVICE_FILE" "$TIMER_FILE"
    if systemctl --user daemon-reload && systemctl --user enable --now flash-windows-gaming-kali-update.timer; then
        log "Weekly automatic FLASH core/UI updates are enabled."
    else
        warn "Could not activate user timer in this desktop session; try enabling it after login."
    fi
else
    log "Weekly auto-update timer not enabled (--no-auto-update or no systemd user manager)."
fi
if ! python3 -c 'import tkinter' >/dev/null 2>&1; then
    warn "Tkinter is unavailable; the CLI works, but the desktop UI needs python3-tk."
fi
log "DirectX Agility SDK reference: retail 1.621.0 (D3D12SDKVersion 621); not injected into Wine."
log "Anti-cheat preflight is available per game: EAC/BattlEye need publisher Proton enablement; Windows kernel-driver anti-cheat requires native Windows."
