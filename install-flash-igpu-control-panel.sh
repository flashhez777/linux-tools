#!/usr/bin/env bash
# FLASH_IGPU_CONTROL_PANEL_INSTALLER_V1
# Install the cross-vendor FLASH graphics control panel on single-GPU laptops.
set -Eeuo pipefail

RAW_BASE="https://raw.githubusercontent.com/flashhez777/linux-tools/main"
TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/flash-igpu-control-panel.XXXXXX")"
trap 'rm -rf -- "$TMP_DIR"' EXIT

info() { printf '[FLASH][INFO] %s\n' "$*"; }
fail() { printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }

command -v curl >/dev/null 2>&1 || fail "curl is required. Install it with: sudo apt install curl"
command -v bash >/dev/null 2>&1 || fail "Bash is required."
command -v apt-get >/dev/null 2>&1 || fail "This automated installer currently targets Kali/Debian-family systems with APT. Other distributions need the documented manual package path."

SOURCE="$TMP_DIR/flash-intel-color.sh"
info "Downloading the FLASH cross-vendor graphics installer..."
curl --fail --location --silent --show-error --retry 3 --retry-delay 2 \
  --connect-timeout 15 --max-time 180 --proto '=https' --tlsv1.2 \
  "$RAW_BASE/flash-intel-color.sh" --output "$SOURCE" ||
  fail "Could not download the FLASH graphics installer."

bash -n "$SOURCE" || fail "The downloaded graphics installer failed Bash syntax validation."
grep -Fq 'FLASH Intel Color Tuner' "$SOURCE" ||
  fail "The downloaded file did not match the expected FLASH installer identity."
grep -Fq 'install_ui()' "$SOURCE" ||
  fail "The downloaded installer does not contain the expected graphics UI installation routine."

info "Installing Mesa, display, telemetry and available vendor firmware dependencies..."
info "The in-kernel i915/Xe or amdgpu driver remains the hardware driver; FLASH does not install a replacement kernel driver."
bash "$TMP_DIR/flash-intel-color.sh" install

info "Installation command completed. The installer creates the FLASH Graphics Control Center shortcut and the NVIDIA Control Panel compatibility shortcut."
info "The NVIDIA Control Panel shortcut launches FLASH iGPU software; it is not NVIDIA software."
