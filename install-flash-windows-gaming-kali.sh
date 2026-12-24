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
EXE_BIN_FILE="$BIN_DIR/flash-windows-gaming-kali-exe"
APPS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
MENU_FILE="$APPS_DIR/flash-windows-gaming-kali.desktop"
EXE_DESKTOP_NAME="flash-windows-gaming-kali-exe.desktop"
EXE_DESKTOP_FILE="$APPS_DIR/$EXE_DESKTOP_NAME"
MIME_PACKAGE_DIR="$DATA_HOME/mime/packages"
MIME_PACKAGE_FILE="$MIME_PACKAGE_DIR/flash-windows-gaming-kali.xml"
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
    [ ! -L "$EXE_BIN_FILE" ] || fail "Windows executable launcher is a symbolic link; refusing removal."
    [ ! -L "$EXE_DESKTOP_FILE" ] || fail "Windows executable desktop entry is a symbolic link; refusing removal."
    [ ! -L "$MIME_PACKAGE_FILE" ] || fail "Windows executable MIME package is a symbolic link; refusing removal."
    [ ! -L "$UI_FILE" ] || fail "UI file is a symbolic link; refusing removal."
    [ ! -L "$MENU_FILE" ] || fail "Menu entry is a symbolic link; refusing removal."
    [ ! -L "$DESKTOP_FILE" ] || fail "Desktop shortcut is a symbolic link; refusing removal."
    restore_exe_mime_default() {
        local mime_type="$1" state_file="$2" current previous
        command -v xdg-mime >/dev/null 2>&1 || return 0
        current="$(xdg-mime query default "$mime_type" 2>/dev/null || true)"
        [ "$current" = "$EXE_DESKTOP_NAME" ] || return 0
        previous=""
        [ ! -f "$state_file" ] || previous="$(cat "$state_file" 2>/dev/null || true)"
        if [ -n "$previous" ] && [ "$previous" != "$EXE_DESKTOP_NAME" ]; then
            xdg-mime default "$previous" "$mime_type" >/dev/null 2>&1 || warn "Could not restore the previous $mime_type handler."
        else
            python3 - "$mime_type" "$EXE_DESKTOP_NAME" <<'PY'
import os
from pathlib import Path
import sys

mime, handler = sys.argv[1:3]
home = Path.home()
config = Path(os.environ.get("XDG_CONFIG_HOME", home / ".config"))
data = Path(os.environ.get("XDG_DATA_HOME", home / ".local/share"))
paths = [config / "mimeapps.list", data / "applications/mimeapps.list",
         home / ".config/mimeapps.list", home / ".local/share/applications/mimeapps.list"]
for path in dict.fromkeys(paths):
    if path.is_symlink() or not path.is_file():
        continue
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        continue
    section = ""
    output = []
    changed = False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            section = stripped[1:-1]
            output.append(line)
            continue
        if section in {"Default Applications", "Added Associations", "Removed Associations"} and "=" in line:
            key, value = line.split("=", 1)
            if key.strip() == mime:
                handlers = [item for item in value.split(";") if item and item != handler]
                if len(handlers) != len([item for item in value.split(";") if item]):
                    changed = True
                    if handlers:
                        output.append(key + "=" + ";".join(handlers) + ";")
                    continue
        output.append(line)
    if changed:
        temporary = path.with_name(path.name + ".flash-tmp")
        try:
            temporary.write_text("\n".join(output) + "\n", encoding="utf-8")
            temporary.replace(path)
        except OSError:
            temporary.unlink(missing_ok=True)
PY
        fi
    }
    restore_exe_mime_default "application/x-ms-dos-executable" "$STATE_DIR/previous-x-ms-dos-executable-mime-default.txt"
    restore_exe_mime_default "application/x-msdownload" "$STATE_DIR/previous-x-msdownload-mime-default.txt"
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
    if [ -f "$EXE_BIN_FILE" ] && grep -Fq 'FLASH_WINDOWS_GAMING_KALI_EXE_HANDLER_V1' "$EXE_BIN_FILE"; then rm -f -- "$EXE_BIN_FILE"; fi
    if [ -f "$EXE_DESKTOP_FILE" ] && grep -Fq 'X-FLASH-WindowsGaming-Managed=true' "$EXE_DESKTOP_FILE"; then rm -f -- "$EXE_DESKTOP_FILE"; fi
    if [ -f "$MIME_PACKAGE_FILE" ] && grep -Fq 'FLASH_WINDOWS_GAMING_KALI_EXE_MIME_V1' "$MIME_PACKAGE_FILE"; then rm -f -- "$MIME_PACKAGE_FILE"; fi
    if command -v update-mime-database >/dev/null 2>&1; then update-mime-database "$DATA_HOME/mime" >/dev/null 2>&1 || true; fi
    log "FLASH launcher removed. Installed system packages and i386 architecture were left intact."
    [ "$PURGE_PREFIX" -eq 1 ] || log "Wine prefixes and installed games were preserved."
    exit 0
fi

[ ! -e "$APP_FILE" ] || grep -Fq '# FLASH_WINDOWS_GAMING_KALI_V1' "$APP_FILE" || fail "Existing application file is not FLASH-managed; refusing to overwrite it."
[ ! -e "$UI_FILE" ] || grep -Fq '# FLASH_WINDOWS_GAMING_KALI_UI_V1' "$UI_FILE" || fail "Existing UI file is not FLASH-managed; refusing to overwrite it."
[ ! -e "$BIN_FILE" ] || grep -Fq 'flash-windows-gaming-kali.py' "$BIN_FILE" || fail "Existing launcher is not FLASH-managed; refusing to overwrite it."
[ ! -e "$UI_BIN_FILE" ] || grep -Fq 'flash-windows-gaming-kali-ui.py' "$UI_BIN_FILE" || fail "Existing UI launcher is not FLASH-managed; refusing to overwrite it."
[ ! -L "$EXE_BIN_FILE" ] || fail "Windows executable launcher is a symbolic link; refusing to overwrite it."
[ ! -L "$EXE_DESKTOP_FILE" ] || fail "Windows executable desktop entry is a symbolic link; refusing to overwrite it."
[ ! -L "$MIME_PACKAGE_FILE" ] || fail "Windows executable MIME package is a symbolic link; refusing to overwrite it."
[ ! -e "$EXE_BIN_FILE" ] || grep -Fq 'FLASH_WINDOWS_GAMING_KALI_EXE_HANDLER_V1' "$EXE_BIN_FILE" || fail "Existing .exe launcher is not FLASH-managed; refusing to overwrite it."
[ ! -e "$EXE_DESKTOP_FILE" ] || grep -Fq 'X-FLASH-WindowsGaming-Managed=true' "$EXE_DESKTOP_FILE" || fail "Existing .exe desktop entry is not FLASH-managed; refusing to overwrite it."
[ ! -e "$MIME_PACKAGE_FILE" ] || grep -Fq 'FLASH_WINDOWS_GAMING_KALI_EXE_MIME_V1' "$MIME_PACKAGE_FILE" || fail "Existing .exe MIME package is not FLASH-managed; refusing to overwrite it."

# i386 is used by many 32-bit Windows games and Wine/Proton components on amd64.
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
          steam-installer lutris steam-devices protontricks umu-launcher joystick evtest usbutils bluez \
          libhidapi-hidraw0 libhidapi-libusb0 libsdl2-2.0-0 libvulkan1 vulkan-tools \
          mesa-vulkan-drivers mesa-utils python3-evdev xdg-utils shared-mime-info \
          libasound2-plugins libpulse0 libfaudio0 libopenal1)
if [ "$NO_I386" -eq 0 ]; then
    PACKAGES+=(wine32:i386 libvulkan1:i386 mesa-vulkan-drivers:i386 libgl1:i386 \
      libasound2-plugins:i386 libpulse0:i386 libfaudio0:i386 libopenal1:i386 \
      libsdl2-2.0-0:i386 libx11-6:i386 libxext6:i386 libxrandr2:i386 \
      libxcursor1:i386 libxi6:i386 libxinerama1:i386 libxxf86vm1:i386 libxrender1:i386 \
      libwayland-client0:i386 libwayland-egl1:i386 libwayland-cursor0:i386 \
      libglib2.0-0:i386 libgstreamer1.0-0:i386 libgstreamer-plugins-base1.0-0:i386 \
      libusb-1.0-0:i386 libudev1:i386 libdbus-1-3:i386 libdrm2:i386 libgbm1:i386 \
      libegl1:i386 libglx0:i386 libxcomposite1:i386 libxfixes3:i386 libxdamage1:i386 \
      libxss1:i386 libxkbcommon0:i386)
fi
if { command -v nvidia-smi >/dev/null 2>&1 || [ -r /proc/driver/nvidia/version ]; } && [ "$NO_I386" -eq 0 ]; then
    PACKAGES+=(nvidia-driver-libs:i386 nvidia-vulkan-icd:i386)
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
cat > "$EXE_BIN_FILE" <<EOF
#!/usr/bin/env bash
# FLASH_WINDOWS_GAMING_KALI_EXE_HANDLER_V1
if [ "\$#" -ne 1 ]; then
    printf '[FLASH][ERROR] Expected one Windows .exe path.\n' >&2
    exit 2
fi
exec "$BIN_FILE" open-exe "\$1"
EOF
chmod 0755 "$EXE_BIN_FILE"

install -d -m 0755 "$MIME_PACKAGE_DIR"
cat > "$MIME_PACKAGE_FILE" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">
  <!-- FLASH_WINDOWS_GAMING_KALI_EXE_MIME_V1 -->
  <mime-type type="application/x-ms-dos-executable">
    <comment>Windows executable</comment>
    <glob pattern="*.exe" case-sensitive="false"/>
    <magic priority="50"><match type="string" value="MZ" offset="0"/></magic>
  </mime-type>
</mime-info>
EOF
chmod 0644 "$MIME_PACKAGE_FILE"
if command -v update-mime-database >/dev/null 2>&1; then
    update-mime-database "$DATA_HOME/mime" || warn "Could not refresh the user MIME database."
fi

cat > "$EXE_DESKTOP_FILE" <<EOF
[Desktop Entry]
Type=Application
Name=FLASH Windows Executable (Proton)
Comment=Run Windows .exe files using Steam Proton
Exec="$EXE_BIN_FILE" %f
TryExec=$EXE_BIN_FILE
Icon=applications-x-executable
Terminal=true
NoDisplay=true
MimeType=application/x-ms-dos-executable;application/x-msdownload;
Categories=Game;Utility;
X-FLASH-WindowsGaming-Managed=true
EOF
chmod 0644 "$EXE_DESKTOP_FILE"
if command -v xdg-mime >/dev/null 2>&1; then
    for mime_type in application/x-ms-dos-executable application/x-msdownload; do
        state_file="$STATE_DIR/previous-${mime_type##*/}-mime-default.txt"
        [ ! -L "$state_file" ] || fail "Refusing symbolic-link MIME association state: $state_file"
        if [ ! -e "$state_file" ]; then
            xdg-mime query default "$mime_type" 2>/dev/null > "$state_file" || : > "$state_file"
            chmod 0600 "$state_file"
        fi
        xdg-mime default "$EXE_DESKTOP_NAME" "$mime_type" || warn "Could not set $mime_type default handler."
    done
    log "Windows .exe files are associated with FLASH and launch through Proton when available."
else
    warn "xdg-mime is unavailable; the .exe handler was installed but could not be made the default."
fi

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
log "Steam/Proton and Lutris packages are installed when Kali APT exposes them; Steam owns Proton runtime installation and updates."
PROTON_FOUND=0
for steam_root in "$HOME/.steam/steam" "$HOME/.local/share/Steam" "$HOME/.var/app/com.valvesoftware.Steam/data/Steam"; do
    for runtime_parent in "$steam_root/steamapps/common" "$steam_root/compatibilitytools.d"; do
        [ -d "$runtime_parent" ] || continue
        if find "$runtime_parent" -maxdepth 3 -type f -name proton -print -quit 2>/dev/null | grep -q .; then
            PROTON_FOUND=1
            break 2
        fi
    done
done
if [ "$PROTON_FOUND" -eq 0 ]; then
    if [ -z "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
        warn "Steam needs a graphical login to download Proton Experimental (App 1493710). Open Steam once, sign in, and finish the Proton download."
    elif command -v steam >/dev/null 2>&1; then
        (nohup steam "steam://install/1493710" >/dev/null 2>&1 </dev/null &)
        log "Requested Proton Experimental from Steam. Sign in if prompted and allow the runtime download to complete."
    elif command -v flatpak >/dev/null 2>&1 && [ -d "$HOME/.var/app/com.valvesoftware.Steam" ]; then
        (nohup flatpak run com.valvesoftware.Steam "steam://install/1493710" >/dev/null 2>&1 </dev/null &)
        log "Requested Proton Experimental from the Steam Flatpak. Sign in if prompted and allow the runtime download to complete."
    else
        warn "Steam client is not available. Install it from Kali's configured repositories, sign in, then install Proton Experimental."
    fi
else
    log "A Proton runtime was already found in a standard Steam library."
fi
log "In Steam, Settings > Compatibility can enable Steam Play for all other titles; FLASH handles associated .exe files directly."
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
