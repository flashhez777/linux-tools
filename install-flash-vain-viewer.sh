#!/usr/bin/env bash
# Install FLASH VAIN Viewer on Kali Linux / Debian-family systems.
set -Eeuo pipefail

REPO_RAW="https://raw.githubusercontent.com/flashhez777/linux-tools/main"
APP_DIR="/opt/flash-vain-viewer"
HELPER_DIR="/usr/libexec/flash-vain-viewer"
BIN="/usr/local/bin/flash-vain-viewer"
DESKTOP_FILE="/usr/share/applications/flash-vain-viewer.desktop"

log()  { printf '\033[1;36m[FLASH-VIEWER]\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m[FLASH-VIEWER][WARN]\033[0m %s\n' "$*" >&2; }
die()  { printf '\033[1;31m[FLASH-VIEWER][ERROR]\033[0m %s\n' "$*" >&2; exit 1; }

[[ $EUID -eq 0 ]] || die "Run as root: curl -fsSL $REPO_RAW/install-flash-vain-viewer.sh | sudo bash"

command -v apt-get >/dev/null 2>&1 || die "This installer requires apt-get (Kali/Debian-family)."
command -v curl >/dev/null 2>&1 || die "curl is required. Install it first."

log "Refreshing APT metadata."
export DEBIAN_FRONTEND=noninteractive
apt-get update -y

# Current Kali/Debian releases split PolicyKit into the daemon and pkexec
# client packages. Install those package names directly; do not use the
# obsolete transitional package name.
log "Installing GUI, SMBIOS, PCI, sensor, SPD, optional MSR and PolicyKit dependencies."
apt-get install -y --no-install-recommends \
  python3 python3-tk curl dmidecode pciutils usbutils ethtool lshw \
  lm-sensors i2c-tools msr-tools polkitd pkexec

command -v pkexec >/dev/null 2>&1 || die "The pkexec executable is still missing after installing polkitd and pkexec. Check APT sources and package configuration."

# Configure the standard in-tree Linux MSR module for automatic boot loading
# on x86. This is read-only telemetry for this application; no generic I/O-port,
# PCI-write or physical-memory interface is installed.
ARCH="$(uname -m)"
if [[ "$ARCH" == "x86_64" || "$ARCH" =~ ^i[3-6]86$ ]]; then
  MODULES_LOAD_FILE="/etc/modules-load.d/flash-vain-viewer.conf"
  if [[ -d /sys/module/msr ]] || { command -v modprobe >/dev/null 2>&1 && modprobe -n -q msr; }; then
    install -d -m 0755 /etc/modules-load.d
    printf '%s\n' 'msr' > "$MODULES_LOAD_FILE"
    chmod 0644 "$MODULES_LOAD_FILE"
    if command -v modprobe >/dev/null 2>&1 && modprobe msr; then
      log "The in-tree MSR module is loaded and configured for automatic loading at boot."
    elif [[ -d /sys/module/msr ]]; then
      log "The in-tree MSR module is already built into or loaded by the kernel."
    else
      warn "The MSR module is configured for boot loading, but could not be loaded now. The viewer will continue without MSR telemetry."
    fi
  else
    warn "This kernel does not expose an MSR module for the running kernel; boot autoload was not configured."
  fi
else
  log "Non-x86 architecture detected; x86 MSR autoload is not applicable."
fi

for package in numactl edac-utils hwloc cpuid; do
  if ! dpkg-query -W "$package" >/dev/null 2>&1; then
    if ! apt-get install -y --no-install-recommends "$package"; then
      warn "Optional package $package could not be installed; its data will be unavailable."
    fi
  fi
done

TMP_DIR="$(mktemp -d)"
cleanup() { rm -rf "$TMP_DIR"; }
trap cleanup EXIT

download() {
  local name="$1"
  log "Downloading $name."
  curl -fL --retry 3 --retry-delay 1 --proto '=https' --tlsv1.2 \
    "$REPO_RAW/$name" -o "$TMP_DIR/$name"
}

download "flash_vain_viewer.py"
download "flash_vain_viewer_core.py"
download "flash_vain_viewer_root.py"

install -d -m 0755 "$APP_DIR" "$HELPER_DIR" "$(dirname "$BIN")" "$(dirname "$DESKTOP_FILE")"
install -m 0644 "$TMP_DIR/flash_vain_viewer_core.py" "$APP_DIR/flash_vain_viewer_core.py"
install -m 0755 "$TMP_DIR/flash_vain_viewer.py" "$APP_DIR/flash_vain_viewer.py"
install -m 0755 "$TMP_DIR/flash_vain_viewer_root.py" "$HELPER_DIR/root-helper.py"

cat > "$BIN" <<'LAUNCHER'
#!/usr/bin/env bash
set -e
exec /usr/bin/python3 /opt/flash-vain-viewer/flash_vain_viewer.py "$@"
LAUNCHER
chmod 0755 "$BIN"

cat > "$DESKTOP_FILE" <<'DESKTOP'
[Desktop Entry]
Type=Application
Name=FLASH VAIN Viewer
GenericName=Hardware Information Viewer
Comment=Read-only CPU, memory, SPD, firmware, sensor and kernel telemetry
Exec=/usr/local/bin/flash-vain-viewer
Icon=computer
Terminal=false
Categories=System;Monitor;Utility;
StartupNotify=true
DESKTOP
chmod 0644 "$DESKTOP_FILE"

# Create a desktop shortcut for the invoking desktop user (not root).
TARGET_USER="${SUDO_USER:-}"
if [[ -z "$TARGET_USER" && -n "${PKEXEC_UID:-}" ]]; then
  TARGET_USER="$(getent passwd "$PKEXEC_UID" | cut -d: -f1 || true)"
fi

if [[ -n "$TARGET_USER" ]] && id "$TARGET_USER" >/dev/null 2>&1; then
  TARGET_PASSWD="$(getent passwd "$TARGET_USER")"
  IFS=: read -r _ _ TARGET_UID TARGET_GID _ TARGET_HOME _ <<< "$TARGET_PASSWD"
  TARGET_DESKTOP=""
  if command -v xdg-user-dir >/dev/null 2>&1 && command -v runuser >/dev/null 2>&1; then
    TARGET_DESKTOP="$(runuser -u "$TARGET_USER" -- env \
      HOME="$TARGET_HOME" \
      XDG_CONFIG_HOME="$TARGET_HOME/.config" \
      xdg-user-dir DESKTOP 2>/dev/null || true)"
  fi

  # Some minimal Kali installations do not install xdg-user-dirs.
  if [[ -z "$TARGET_DESKTOP" || "$TARGET_DESKTOP" != /* ]]; then
    TARGET_DESKTOP="$TARGET_HOME/Desktop"
  fi

  install -d -o "$TARGET_UID" -g "$TARGET_GID" -m 0755 "$TARGET_DESKTOP"
  DESKTOP_SHORTCUT="$TARGET_DESKTOP/FLASH VAIN Viewer.desktop"
  install -o "$TARGET_UID" -g "$TARGET_GID" -m 0755 \
    "$DESKTOP_FILE" "$DESKTOP_SHORTCUT"

  # Mark the launcher trusted on desktops that support GIO metadata.
  if command -v gio >/dev/null 2>&1 && command -v runuser >/dev/null 2>&1; then
    if ! runuser -u "$TARGET_USER" -- env HOME="$TARGET_HOME" \
      gio set "$DESKTOP_SHORTCUT" metadata::trusted true >/dev/null 2>&1; then
      warn "Could not set GIO trust metadata; the shortcut is executable. Your desktop may ask you to allow launching it once."
    fi
  fi

  log "Desktop shortcut created for $TARGET_USER: $DESKTOP_SHORTCUT"
else
  warn "No invoking desktop user was detected. The application-menu entry was created, but no per-user Desktop shortcut was added. Re-run with sudo from the desktop user's session."
fi

log "Checking Python syntax."
/usr/bin/python3 -m py_compile \
  "$APP_DIR/flash_vain_viewer.py" \
  "$APP_DIR/flash_vain_viewer_core.py" \
  "$HELPER_DIR/root-helper.py"

if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$(dirname "$DESKTOP_FILE")" >/dev/null 2>&1 || true
fi

log "Installation complete."
printf '\n'
printf 'Launch from the application menu or run:\n'
printf '  flash-vain-viewer\n\n'
printf 'Desktop shortcut: FLASH VAIN Viewer.desktop (for the invoking user)\n\n'
printf 'The main GUI runs unprivileged; fixed hardware probes request administrator authentication only when needed.\n'
printf 'The standard in-tree msr module is configured for automatic x86 boot loading when available.\n'
printf 'The application does not configure startup services or persistent kernel parameters.\n'
