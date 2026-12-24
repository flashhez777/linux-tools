#!/usr/bin/env bash
set -Eeuo pipefail

FLASH_RAW_BASE="${FLASH_RAW_BASE:-https://raw.githubusercontent.com/flashhez777/linux-tools/main}"
FLASH_INSTALL_DIR="/usr/local/lib/flash-hybrid-gpu"
FLASH_BIN="/usr/local/bin/flash-hybrid-gpu"
PACKAGES=(
  qemu-system-x86
  qemu-utils
  qemu-system-gui
  7zip
  psmisc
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



APT_LOCK_TIMEOUT="${FLASH_APT_LOCK_TIMEOUT:-900}"
APT_LOCK_FILES=(
  /var/lib/dpkg/lock-frontend
  /var/lib/dpkg/lock
  /var/lib/apt/lists/lock
  /var/cache/apt/archives/lock
)

[[ "$APT_LOCK_TIMEOUT" =~ ^[0-9]+$ ]] || die "FLASH_APT_LOCK_TIMEOUT must be an integer number of seconds."
(( APT_LOCK_TIMEOUT >= 30 && APT_LOCK_TIMEOUT <= 3600 )) || die "FLASH_APT_LOCK_TIMEOUT must be between 30 and 3600 seconds."

apt_lock_holders() {
  local lock pids=""
  command -v fuser >/dev/null 2>&1 || return 0
  for lock in "${APT_LOCK_FILES[@]}"; do
    [[ -e "$lock" ]] || continue
    local holder
    holder="$(fuser "$lock" 2>/dev/null || true)"
    [[ -z "$holder" ]] || pids+=" $holder"
  done
  printf '%s\n' "$pids" | tr ' ' '\n' | awk 'NF && !seen[$0]++' | paste -sd ' ' -
}

wait_for_apt_locks() {
  local started="$SECONDS" holders pid process_name
  while true; do
    holders="$(apt_lock_holders)"
    [[ -n "$holders" ]] || return 0
    local elapsed=$((SECONDS - started))
    if (( elapsed >= APT_LOCK_TIMEOUT )); then
      die "APT/dpkg is still using its package database after ${APT_LOCK_TIMEOUT}s (PID(s): ${holders}). Let that operation finish, then rerun this installer. FLASH will not remove package-manager lock files."
    fi
    log INFO "Waiting for existing APT/dpkg operation (PID(s): ${holders}); package-manager locks are left untouched."
    for pid in $holders; do
      process_name="$(ps -p "$pid" -o comm= 2>/dev/null | tr -d '\n' || true)"
      [[ -z "$process_name" ]] || log INFO "PID ${pid}: ${process_name}"
    done
    sleep 5
  done
}

apt_get_with_lock_wait() {
  local started="$SECONDS" log_file status holders
  while true; do
    wait_for_apt_locks
    log_file="$(mktemp)"
    if apt-get "$@" 2>&1 | tee "$log_file"; then
      rm -f "$log_file"
      return 0
    else
      status=$?
    fi

    if ! grep -Eqi 'Could not get lock|Unable to acquire .*lock|is held by process' "$log_file"; then
      rm -f "$log_file"
      return "$status"
    fi
    rm -f "$log_file"
    holders="$(apt_lock_holders)"
    if (( SECONDS - started >= APT_LOCK_TIMEOUT )); then
      die "APT could not acquire its lock within ${APT_LOCK_TIMEOUT}s. Existing package-manager operations were not interrupted; rerun after they finish."
    fi
    log WARN "APT reported a lock race${holders:+ (PID(s): ${holders})}; retrying safely in 5 seconds."
    sleep 5
  done
}

export DEBIAN_FRONTEND=noninteractive
log INFO "Refreshing apt package indexes..."
apt_get_with_lock_wait update
log INFO "Installing QEMU, VirtIO GPU, VirGL, and Mesa userspace packages..."
apt_get_with_lock_wait install -y --no-install-recommends "${PACKAGES[@]}"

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
log INFO "Start a Kali guest without an ISO using: flash-hybrid-gpu run --name kali-guest --memory-mib 4096 --cpus 4"
log INFO "Start a guest with an ISO using: flash-hybrid-gpu run --name kali-guest --iso /path/to/installer.iso"
log WARN "The virtual adapter is VirtIO/VirGL, not NVIDIA hardware. No host kernel, PCI, initramfs, or NVIDIA driver policy was changed."
