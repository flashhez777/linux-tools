#!/usr/bin/env bash
# Remove FLASH's nvdriver integration and return module policy to the distribution.
set -Eeuo pipefail

log() { printf '[FLASH][NVDRIVER-UNINSTALL] %s\n' "$*"; }
die() { printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }

if [[ \${EUID:-$(id -u)} -ne 0 ]]; then
  die "Run as root: curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/uninstall-flash-nvdriver-kali.sh | sudo bash"
fi
command -v git >/dev/null 2>&1 || die "git is required."
command -v sudo >/dev/null 2>&1 || die "sudo is required by the upstream uninstaller."
command -v update-initramfs >/dev/null 2>&1 || die "update-initramfs is required."

REPO_DIR="\${FLASH_NVD_REPO_DIR:-/opt/flash/linux-tools-nvdriver}"
if [[ -f "\${BASH_SOURCE[0]:-}" && -f "$(dirname -- "\${BASH_SOURCE[0]}")/flash_nvdriver_manager.py" ]]; then
  REPO_DIR="$(cd -- "$(dirname -- "\${BASH_SOURCE[0]}")" && pwd -P)"
elif [[ ! -f "$REPO_DIR/drivers/nvdriver/uninstall.sh" ]]; then
  [[ ! -e "$REPO_DIR" ]] || die "$REPO_DIR exists but does not contain the FLASH nvdriver checkout. Set FLASH_NVD_REPO_DIR to the correct path."
  log "Downloading FLASH and its pinned nvdriver submodule so the upstream uninstaller is available."
  install -d -m 0755 "$(dirname -- "$REPO_DIR")"
  git clone --depth 1 --filter=blob:none --recurse-submodules --shallow-submodules \
    https://github.com/flashhez777/linux-tools.git "$REPO_DIR"
fi

SOURCE_DIR="$REPO_DIR/drivers/nvdriver"
[[ -f "$SOURCE_DIR/uninstall.sh" ]] || die "Pinned upstream uninstall.sh is missing at $SOURCE_DIR."
log "Running the upstream nvdriver uninstaller."
(
  cd -- "$SOURCE_DIR"
  UNLOAD=1 bash uninstall.sh
)

KERNEL="$(uname -r)"
log "Rebuilding initramfs for kernel $KERNEL."
update-initramfs -u -k "$KERNEL"

remove_owned_helper() {
  local path="$1"
  local marker="$2"
  if [[ -L "$path" ]]; then
    log "Preserving symlink at $path; it is not removed automatically."
  elif [[ -f "$path" ]] && grep -qF "$marker" "$path"; then
    rm -f -- "$path"
    log "Removed FLASH helper $path."
  elif [[ -e "$path" ]]; then
    log "Preserving non-FLASH file at $path."
  fi
}

remove_owned_helper /usr/local/bin/flash-nvidia-offload FLASH_NVIDIA_PRIME_OFFLOAD_HELPER
remove_owned_helper /usr/local/bin/flash-nvidia-display FLASH_NVIDIA_DISPLAY_ROUTING_HELPER

log "Uninstall and initramfs update completed. Verify the distribution driver and reboot when convenient."
