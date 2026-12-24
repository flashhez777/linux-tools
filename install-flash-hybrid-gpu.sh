#!/usr/bin/env bash
set -Eeuo pipefail

FLASH_RAW_BASE="${FLASH_RAW_BASE:-https://raw.githubusercontent.com/flashhez777/linux-tools/main}"
FLASH_INSTALL_DIR="/usr/local/lib/flash-hybrid-gpu"
FLASH_BIN="/usr/local/bin/flash-hybrid-gpu"
PACKAGES=(
  qemu-system-x86
  qemu-utils
  qemu-system-gui
  libvirglrenderer1
  libgl1-mesa-dri
  mesa-utils
  mesa-vulkan-drivers
)

log() { printf '[FLASH][%s] %s\n' "$1" "$2"; }
die() { log ERROR "$1" >&2; exit 1; }

[[ "${EUID}" -eq 0 ]] || die "Run this installer with sudo/root."
command -v apt-get >/dev/null 2>&1 || die "This installer supports Kali/Debian/Ubuntu systems with apt-get."
command -v curl >/dev/null 2>&1 || die "curl is required."
command -v python3 >/dev/null 2>&1 || die "python3 is required."

if [[ -r /etc/os-release ]]; then
  # shellcheck disable=SC1091
  . /etc/os-release
  case "${ID:-}" in
    kali|debian|ubuntu|linuxmint|pop) ;;
    *) log WARN "Detected ${PRETTY_NAME:-unknown OS}; proceeding with Debian-compatible apt packages." ;;
  esac
fi

export DEBIAN_FRONTEND=noninteractive
log INFO "Refreshing apt package indexes..."
apt-get update
log INFO "Installing QEMU, VirtIO GPU, VirGL, and Mesa userspace packages..."
apt-get install -y --no-install-recommends "${PACKAGES[@]}"

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
log INFO "Downloading the FLASH hybrid GPU manager..."
curl -fsSL --retry 3 --connect-timeout 15 \
  "$FLASH_RAW_BASE/flash_hybrid_gpu.py" -o "$work/flash_hybrid_gpu.py"
python3 -m py_compile "$work/flash_hybrid_gpu.py" || die "Downloaded Python manager failed compilation."
install -d -m 0755 "$FLASH_INSTALL_DIR"
install -m 0755 "$work/flash_hybrid_gpu.py" "$FLASH_INSTALL_DIR/flash_hybrid_gpu.py"

cat > "$work/flash-hybrid-gpu" <<'WRAPPER'
#!/usr/bin/env sh
exec /usr/bin/python3 /usr/local/lib/flash-hybrid-gpu/flash_hybrid_gpu.py "$@"
WRAPPER
install -m 0755 "$work/flash-hybrid-gpu" "$FLASH_BIN"

log OK "FLASH hybrid GPU virtualization tools installed."
log INFO "Inspect the host and QEMU capabilities with: flash-hybrid-gpu status"
log INFO "Create a 64 GiB guest disk with: flash-hybrid-gpu create --name kali-guest --disk-gb 64"
log INFO "Start a guest with an ISO using: flash-hybrid-gpu run --name kali-guest --iso /path/to/installer.iso"
log WARN "The virtual adapter is VirtIO/VirGL, not NVIDIA hardware. No host kernel, PCI, initramfs, or NVIDIA driver policy was changed."
