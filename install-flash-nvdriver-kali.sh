#!/usr/bin/env bash
# Install FLASH's pinned nvdriver as a compute-only secondary GPU on Kali.
set -Eeuo pipefail

log() { printf '[FLASH][NVDRIVER-INSTALL] %s\n' "$*"; }
die() { printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }

if [[ \${EUID:-$(id -u)} -ne 0 ]]; then
  die "Run as root: curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-nvdriver-kali.sh | sudo bash"
fi
command -v apt-get >/dev/null 2>&1 || die "Kali/Debian APT is required."
command -v dpkg-query >/dev/null 2>&1 || die "dpkg-query is required."

KERNEL="$(uname -r)"
HEADER_DIR="/lib/modules/$KERNEL/build"
PACKAGES=(
  build-essential git curl ca-certificates python3 binutils kmod zstd mokutil
  clang lld llvm libelf-dev libssl-dev dwarves psmisc initramfs-tools sudo
)

log "Installing Kali/Debian build and kernel-management prerequisites."
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends "\${PACKAGES[@]}"

if [[ ! -e "$HEADER_DIR" ]]; then
  log "Installing headers matching the running kernel: $KERNEL"
  if ! apt-get install -y "linux-headers-$KERNEL"; then
    log "Exact running-kernel headers are unavailable; installing the Kali AMD64 headers meta-package."
    apt-get install -y linux-headers-amd64 || true
  fi
fi
[[ -e "$HEADER_DIR" ]] || die "Matching headers for running kernel $KERNEL are still missing. Reboot into a kernel with installed headers, then rerun."

CARGO_HOME="\${CARGO_HOME:-/root/.cargo}"
RUSTUP_HOME="\${RUSTUP_HOME:-/root/.rustup}"
export CARGO_HOME RUSTUP_HOME
export PATH="$CARGO_HOME/bin:$PATH"

if ! command -v rustup >/dev/null 2>&1; then
  log "Installing the official rustup toolchain manager."
  rustup_installer="$(mktemp)"
  trap 'rm -f -- "$rustup_installer"' EXIT
  curl --proto '=https' --tlsv1.2 -fsSL --retry 3 https://sh.rustup.rs -o "$rustup_installer"
  sh "$rustup_installer" -y --no-modify-path --profile minimal --default-toolchain none
  rm -f -- "$rustup_installer"
  trap - EXIT
fi

case "$(dpkg --print-architecture)" in
  amd64) RUST_TARGET="x86_64-unknown-none" ;;
  arm64) RUST_TARGET="aarch64-unknown-none" ;;
  *) die "Unsupported Debian architecture: $(dpkg --print-architecture)" ;;
esac
log "Installing the pinned upstream Rust 1.100.0 toolchain and $RUST_TARGET target."
rustup toolchain install 1.100.0 --profile minimal --component rustfmt --component clippy --target "$RUST_TARGET"

REPO_DIR="\${FLASH_NVD_REPO_DIR:-/opt/flash/linux-tools-nvdriver}"
if [[ -f "\${BASH_SOURCE[0]:-}" && -f "$(dirname -- "\${BASH_SOURCE[0]}")/flash_nvdriver_manager.py" ]]; then
  REPO_DIR="$(cd -- "$(dirname -- "\${BASH_SOURCE[0]}")" && pwd -P)"
elif [[ -d "$REPO_DIR/.git" && -f "$REPO_DIR/flash_nvdriver_manager.py" ]]; then
  log "Using existing FLASH installer checkout at $REPO_DIR"
else
  [[ ! -e "$REPO_DIR" ]] || die "$REPO_DIR already exists but is not a usable FLASH checkout. Set FLASH_NVD_REPO_DIR to another empty path."
  log "Downloading FLASH linux-tools and the pinned nvdriver submodule."
  install -d -m 0755 "$(dirname -- "$REPO_DIR")"
  git clone --depth 1 --filter=blob:none --recurse-submodules --shallow-submodules \
    https://github.com/flashhez777/linux-tools.git "$REPO_DIR"
fi

git -C "$REPO_DIR" submodule update --init --recursive drivers/nvdriver
[[ -f "$REPO_DIR/flash_nvdriver_manager.py" ]] || die "FLASH NVIDIA driver manager was not found in the checkout."
[[ -f "$REPO_DIR/drivers/nvdriver/install.sh" ]] || die "Pinned nvdriver source was not downloaded."

log "Running hardware-aware secondary-dGPU preflight, build, install and post-install verification."
exec python3 "$REPO_DIR/flash_nvdriver_manager.py" install \
  --source-dir "$REPO_DIR/drivers/nvdriver" "$@"
