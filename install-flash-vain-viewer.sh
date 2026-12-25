#!/usr/bin/env bash
# Install FLASH VAIN Viewer on Kali Linux / Debian-family systems.
set -Eeuo pipefail

REPO_REF="${FLASH_VAIN_VIEWER_REF:-main}"
[[ "$REPO_REF" =~ ^[A-Za-z0-9._/-]+$ ]] || die "Invalid FLASH_VAIN_VIEWER_REF."
REPO_RAW="https://raw.githubusercontent.com/flashhez777/linux-tools/$REPO_REF"
APP_DIR="/opt/flash-vain-viewer"
HELPER_DIR="/usr/libexec/flash-vain-viewer"
BIN="/usr/local/bin/flash-vain-viewer"
DESKTOP_FILE="/usr/share/applications/flash-vain-viewer.desktop"
POLICY_DIR="/usr/share/polkit-1/actions"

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

# Load only standard kernel telemetry modules that exist for this running kernel.
# The list is deliberately limited to MSR and known SPD EEPROM drivers. No raw
# i2c-dev interface, arbitrary port I/O, PCI writes or physical-memory driver is installed.
ARCH="$(uname -m)"
BOOT_MODULES=()
if [[ "$ARCH" == "x86_64" || "$ARCH" =~ ^i[3-6]86$ ]]; then
  if [[ -d /sys/module/msr ]] || { command -v modprobe >/dev/null 2>&1 && modprobe -n -q msr; }; then
    BOOT_MODULES+=(msr)
  else
    warn "The current kernel does not provide the standard x86 MSR module."
  fi
else
  log "Non-x86 architecture detected; MSR module loading is not applicable."
fi

# ee1004 handles DDR4 SPD; spd5118 handles JEDEC DDR5 SPD hubs; at24/eeprom
# support EEPROMs already described to the kernel by firmware/platform code.
for module in ee1004 spd5118 at24 eeprom; do
  if [[ -d "/sys/module/$module" ]] || {
    command -v modprobe >/dev/null 2>&1 && modprobe -n -q "$module";
  }; then
    BOOT_MODULES+=("$module")
  else
    warn "SPD driver $module is not available in the running kernel; skipping it."
  fi
done

MODULES_LOAD_FILE="/etc/modules-load.d/flash-vain-viewer.conf"
if (( ${#BOOT_MODULES[@]} > 0 )); then
  install -d -m 0755 /etc/modules-load.d
  printf '%s\n' "${BOOT_MODULES[@]}" > "$MODULES_LOAD_FILE"
  chmod 0644 "$MODULES_LOAD_FILE"
  if command -v modprobe >/dev/null 2>&1; then
    for module in "${BOOT_MODULES[@]}"; do
      if [[ ! -d "/sys/module/$module" ]] && ! modprobe "$module"; then
        warn "Could not load optional telemetry module $module now. It remains configured for boot loading."
      fi
    done
  fi
  log "Configured supported telemetry modules for automatic boot loading: ${BOOT_MODULES[*]}"
else
  rm -f "$MODULES_LOAD_FILE"
  warn "No supported MSR or SPD telemetry modules were found for this kernel."
fi

for package in dkms build-essential numactl edac-utils hwloc cpuid hwinfo inxi mesa-utils vulkan-tools clinfo smartmontools nvme-cli; do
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
  mkdir -p "$(dirname "$TMP_DIR/$name")"
  curl -fL --retry 3 --retry-delay 1 --proto '=https' --tlsv1.2 \
    "$REPO_RAW/$name" -o "$TMP_DIR/$name"
}

download "flash_vain_viewer.py"
download "flash_vain_driver_inventory.py"
download "scripts/flash-vain-viewer-root"
download "polkit/org.flash.vain-viewer.policy"
download "flash_vain_viewer_modern.py"
download "flash_vain_viewer_core.py"
download "flash_vain_viewer_kernel.py"
download "flash_vain_viewer_profiles.py"
download "flash_vain_viewer_advanced.py"
download "flash_vain_hardware_access.py"
download "flash_vain_safe_controls.py"
download "flash_vain_viewer_root.py"
download "drivers/flash-vain-ro/flash_vain_ro.c"
download "drivers/flash-vain-ro/Makefile"
download "drivers/flash-vain-ro/dkms.conf"

install -d -m 0755 "$APP_DIR" "$HELPER_DIR" "$POLICY_DIR" "$(dirname "$BIN")" "$(dirname "$DESKTOP_FILE")"
install -m 0644 "$TMP_DIR/flash_vain_viewer_core.py" "$APP_DIR/flash_vain_viewer_core.py"
install -m 0644 "$TMP_DIR/flash_vain_viewer_kernel.py" "$APP_DIR/flash_vain_viewer_kernel.py"
install -m 0644 "$TMP_DIR/flash_vain_viewer_profiles.py" "$APP_DIR/flash_vain_viewer_profiles.py"
install -m 0644 "$TMP_DIR/flash_vain_viewer_advanced.py" "$APP_DIR/flash_vain_viewer_advanced.py"
install -m 0644 "$TMP_DIR/flash_vain_hardware_access.py" "$APP_DIR/flash_vain_hardware_access.py"
install -m 0644 "$TMP_DIR/flash_vain_safe_controls.py" "$APP_DIR/flash_vain_safe_controls.py"
install -m 0644 "$TMP_DIR/flash_vain_driver_inventory.py" "$APP_DIR/flash_vain_driver_inventory.py"
install -m 0755 "$TMP_DIR/flash_vain_viewer.py" "$APP_DIR/flash_vain_viewer.py"
install -m 0644 "$TMP_DIR/flash_vain_viewer_modern.py" "$APP_DIR/flash_vain_viewer_modern.py"
install -m 0755 "$TMP_DIR/flash_vain_viewer_root.py" "$HELPER_DIR/root-helper.py"
install -m 0755 "$TMP_DIR/scripts/flash-vain-viewer-root" "$HELPER_DIR/root-helper"
install -m 0644 "$TMP_DIR/polkit/org.flash.vain-viewer.policy" "$POLICY_DIR/org.flash.vain-viewer.policy"

# Build the independent, fixed-allowlist read-only MSR telemetry module with
# DKMS when matching headers are installed. Never change Secure Boot policy.
DRIVER_VERSION="1.0.0"
DRIVER_SOURCE="/usr/src/flash-vain-ro-$DRIVER_VERSION"
if [[ "$(uname -m)" == "x86_64" ]]; then
  if command -v dkms >/dev/null 2>&1 && command -v make >/dev/null 2>&1; then
    KERNEL_RELEASE="$(uname -r)"
    if [[ ! -e "/lib/modules/$KERNEL_RELEASE/build" ]] && command -v apt-cache >/dev/null 2>&1; then
      HEADER_PACKAGE="linux-headers-$KERNEL_RELEASE"
      if apt-cache show "$HEADER_PACKAGE" >/dev/null 2>&1; then
        apt-get install -y --no-install-recommends "$HEADER_PACKAGE" || \
          warn "Could not install matching kernel headers; the optional driver will not be built."
      fi
    fi

    if [[ -e "/lib/modules/$KERNEL_RELEASE/build" ]]; then
      install -d -m 0755 "$DRIVER_SOURCE"
      install -m 0644 "$TMP_DIR/drivers/flash-vain-ro/flash_vain_ro.c" "$DRIVER_SOURCE/flash_vain_ro.c"
      install -m 0644 "$TMP_DIR/drivers/flash-vain-ro/Makefile" "$DRIVER_SOURCE/Makefile"
      install -m 0644 "$TMP_DIR/drivers/flash-vain-ro/dkms.conf" "$DRIVER_SOURCE/dkms.conf"

      dkms remove -m flash-vain-ro -v "$DRIVER_VERSION" --all >/dev/null 2>&1 || true
      if dkms add -m flash-vain-ro -v "$DRIVER_VERSION" &&
         dkms build -m flash-vain-ro -v "$DRIVER_VERSION" -k "$KERNEL_RELEASE" &&
         dkms install -m flash-vain-ro -v "$DRIVER_VERSION" -k "$KERNEL_RELEASE"; then
        depmod -a "$KERNEL_RELEASE" || true
        if modprobe flash_vain_ro && [[ -c /dev/flash-vain-ro ]]; then
          install -d -m 0755 /etc/modules-load.d
          printf '%s\n' flash_vain_ro > /etc/modules-load.d/flash-vain-ro.conf
          chmod 0644 /etc/modules-load.d/flash-vain-ro.conf
          log "FLASH read-only kernel telemetry driver built, loaded and configured for boot auto-load."
        else
          rm -f /etc/modules-load.d/flash-vain-ro.conf
          warn "The module built but was rejected or could not create /dev/flash-vain-ro. Secure Boot/signature policy has not been changed; the standard in-tree telemetry interfaces remain active."
        fi
      else
        rm -f /etc/modules-load.d/flash-vain-ro.conf
        warn "DKMS could not build/install flash_vain_ro for $KERNEL_RELEASE. The main Viewer and standard kernel telemetry remain available."
      fi
    else
      warn "Matching headers for $KERNEL_RELEASE were not found. The read-only DKMS driver source was not compiled; install matching headers and rerun this installer to enable it."
    fi
  else
    warn "DKMS or make is unavailable; the optional read-only kernel driver will not be built."
  fi
else
  log "The optional FLASH MSR telemetry module is x86_64-only; using the native hardware interfaces for this architecture."
fi

cat > "$BIN" <<'LAUNCHER'
#!/usr/bin/env bash
set -e
exec /usr/bin/python3 /opt/flash-vain-viewer/flash_vain_viewer_modern.py "$@"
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
  "$APP_DIR/flash_vain_viewer_modern.py" \
  "$APP_DIR/flash_vain_viewer_core.py" \
  "$APP_DIR/flash_vain_viewer_kernel.py" \
  "$APP_DIR/flash_vain_viewer_profiles.py" \
  "$APP_DIR/flash_vain_viewer_advanced.py" \
  "$APP_DIR/flash_vain_hardware_access.py" \
  "$APP_DIR/flash_vain_safe_controls.py" \
  "$APP_DIR/flash_vain_driver_inventory.py" \
  "$HELPER_DIR/root-helper.py"

if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$(dirname "$DESKTOP_FILE")" >/dev/null 2>&1 || true
fi

log "Installation complete."
printf '\n'
printf 'Launch from the application menu or run:\n'
printf '  flash-vain-viewer\n\n'
printf 'Desktop shortcut: FLASH VAIN Viewer.desktop (for the invoking user)\n\n'
printf 'The main GUI runs unprivileged; its fixed PolicyKit helper requests administrator authentication only after an explicit hardware action.\n'
printf 'Modern hardware explorer, live sensor-history graph, USB/HID/input inventory, kernel driver catalogue, vendor-gated telemetry module loading, GPU/PCIe/VRAM data, CPUID and read-only SMART are enabled where drivers expose them.\n'
printf 'Available standard MSR and SPD EEPROM telemetry modules are configured for automatic boot loading.\n'
printf 'The optional flash_vain_ro DKMS module is auto-loaded only when it builds, passes kernel module policy and loads successfully.\n'
printf 'The application does not configure startup services or persistent kernel parameters.\n'
