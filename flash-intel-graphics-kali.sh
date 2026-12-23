#!/usr/bin/env bash
# FLASH // Kali Linux Intel UHD Graphics Installer
# FLASH_INTEL_GRAPHICS_INSTALLER_V1
set -Eeuo pipefail

readonly REPOSITORY_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-intel-graphics-kali.sh"
readonly APT_DPKG_LOCK_TIMEOUT_SECONDS=600

log()  { printf '[FLASH][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }

usage() {
cat <<'USAGE'
FLASH // Kali Linux Intel UHD Graphics Installer

Installs Linux-native Intel graphics support:
  - i915 / xe kernel drivers (provided by the Linux kernel)
  - Mesa OpenGL / 3D acceleration and Mesa Vulkan drivers
  - Intel firmware and VA-API video acceleration where available

Install as your normal user:
  tmp="$(mktemp)" && curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-intel-graphics-kali.sh -o "$tmp" && bash -n "$tmp" && bash "$tmp"; flash_exit_code=$?; rm -f -- "$tmp"; exit "$flash_exit_code"

Diagnostics only:
  tmp="$(mktemp)" && curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-intel-graphics-kali.sh -o "$tmp" && bash -n "$tmp" && bash "$tmp" --diagnose; flash_exit_code=$?; rm -f -- "$tmp"; exit "$flash_exit_code"

Important:
  - Intel UHD is an integrated GPU. It shares system RAM and cannot be
    converted into a physically dedicated GPU by installing software.
  - "VGA compatible controller" is a normal PCI label for many iGPUs;
    a device does not need to be labelled "3D controller".
  - No NVIDIA driver, fake PCI device, BIOS change, bootloader change,
    graphics-module reload, desktop restart, or automatic reboot is used.
USAGE
}

fetch_file() {
    curl --fail --location --silent --show-error --retry 3 --retry-delay 2 \
        --connect-timeout 15 --max-time 180 --proto '=https' --tlsv1.2 \
        "$1" --output "$2"
}

check_os() {
    [[ -r /etc/os-release ]] || fail "Cannot read /etc/os-release."
    # shellcheck disable=SC1091
    . /etc/os-release
    case "${ID:-}" in
        kali|debian|ubuntu) ;;
        *) case " ${ID_LIKE:-} " in
               *" debian "*) ;;
               *) fail "Kali Linux or a Debian-family distribution is required. Detected: ${PRETTY_NAME:-unknown}." ;;
           esac ;;
    esac
}

find_intel_gpus() {
    INTEL_GPU_PATHS=()
    INTEL_GPU_DRIVERS=()
    # PCI class 0x03 means a display controller; Intel vendor ID is 0x8086.
    for device in /sys/bus/pci/devices/*; do
        [[ -r "$device/vendor" && -r "$device/class" ]] || continue
        [[ "$(<"$device/vendor")" == "0x8086" && "$(<"$device/class")" == 0x03* ]] || continue
        driver="not bound"
        [[ -L "$device/driver" ]] && driver="$(basename -- "$(readlink -f -- "$device/driver")")"
        INTEL_GPU_PATHS+=("$device")
        INTEL_GPU_DRIVERS+=("$driver")
    done
}

show_inventory() {
    printf '\nDetected display controller(s):\n'
    if command -v lspci >/dev/null 2>&1; then
        lspci -D -nnk 2>/dev/null | grep -A4 -Ei \
            'VGA compatible controller|3D controller|Display controller' || true
    else
        printf 'lspci is not installed; using PCI sysfs.\n'
    fi
    find_intel_gpus
    if ((${#INTEL_GPU_PATHS[@]} == 0)); then
        warn "No Intel PCI graphics device found (vendor 0x8086, class 0x03)."
        return 1
    fi
    printf '\nIntel GPU binding:\n'
    for i in "${!INTEL_GPU_PATHS[@]}"; do
        printf '  %s | driver: %s\n' "${INTEL_GPU_PATHS[$i]##*/}" "${INTEL_GPU_DRIVERS[$i]}"
    done
}

diagnose() {
    printf '\nFLASH // INTEL GRAPHICS DIAGNOSTICS\n'
    [[ -r /etc/os-release ]] && { . /etc/os-release; printf 'OS: %s\n' "${PRETTY_NAME:-unknown}"; }
    printf 'Kernel: %s\nArchitecture: %s\n' "$(uname -r)" "$(dpkg --print-architecture 2>/dev/null || uname -m)"
    show_inventory || true
    printf '\nLoaded Intel modules:\n'
    if command -v lsmod >/dev/null 2>&1; then
        lsmod 2>/dev/null | grep -E '^(i915|xe)[[:space:]]' || printf 'No i915/xe module listed.\n'
    else
        printf 'lsmod is unavailable.\n'
    fi
    printf '\nDRM device nodes:\n'
    [[ -d /dev/dri ]] && ls -l /dev/dri/ || printf '/dev/dri is missing.\n'
    printf '\nOpenGL renderer:\n'
    if command -v glxinfo >/dev/null 2>&1; then
        glxinfo -B 2>&1 | grep -E 'direct rendering|OpenGL vendor|OpenGL renderer|OpenGL core profile' || true
    else
        printf 'glxinfo is not installed.\n'
    fi
    printf '\nVA-API:\n'
    if command -v vainfo >/dev/null 2>&1; then
        { vainfo 2>&1 || true; } | sed -n '1,20p'
    else
        printf 'vainfo is not installed.\n'
    fi
    printf '\nVulkan:\n'
    if command -v vulkaninfo >/dev/null 2>&1; then
        { vulkaninfo --summary 2>&1 || true; } | sed -n '1,20p'
    else
        printf 'vulkan-tools is not installed.\n'
    fi
}

package_available() {
    local candidate
    candidate="$(apt-cache policy "$1" 2>/dev/null | awk '/Candidate:/ {print $2; exit}')"
    [[ -n "$candidate" && "$candidate" != "(none)" ]]
}

if [[ "${1:-}" == "--help" || "${1:-}" == "-h" ]]; then usage; exit 0; fi
if [[ "${1:-}" == "--diagnose" ]]; then
    [[ "$#" -eq 1 ]] || fail "Unexpected arguments with --diagnose."
    diagnose
    exit 0
fi

if [[ "${1:-}" != "--root-install" ]]; then
    [[ "$#" -eq 0 ]] || fail "Unsupported argument: $1"
    [[ "$EUID" -ne 0 ]] || fail "Run as your normal desktop user, not with sudo."
    check_os
    command -v sudo >/dev/null 2>&1 || fail "sudo is required."
    command -v curl >/dev/null 2>&1 || fail "curl is required."
    TEMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/flash-intel-graphics.XXXXXX")"
    trap 'rm -rf -- "$TEMP_DIR"' EXIT
    LATEST_SCRIPT="$TEMP_DIR/flash-intel-graphics-kali.sh"
    log "Downloading latest installer and validating it before sudo..."
    fetch_file "$REPOSITORY_URL" "$LATEST_SCRIPT"
    [[ -s "$LATEST_SCRIPT" ]] || fail "Downloaded installer is empty."
    grep -Fq "FLASH_INTEL_GRAPHICS_INSTALLER_V1" "$LATEST_SCRIPT" || fail "Installer identity check failed."
    bash -n "$LATEST_SCRIPT" || fail "Downloaded installer failed Bash syntax validation."
    find_intel_gpus
    ((${#INTEL_GPU_PATHS[@]} > 0)) || { show_inventory || true; fail "No Intel GPU is visible on the PCI bus. Nothing was installed."; }
    sudo -v
    if sudo bash "$LATEST_SCRIPT" --root-install; then
        printf '\n'
        if command -v glxinfo >/dev/null 2>&1; then
            renderer="$(glxinfo -B 2>&1 | awk -F': ' '/OpenGL renderer string:/ {print $2; exit}' || true)"
            if [[ -n "$renderer" ]]; then
                printf 'OpenGL renderer: %s\n' "$renderer"
                grep -Eqi 'llvmpipe|softpipe|swrast' <<<"$renderer" && warn "Software rendering is still active; Intel hardware acceleration is not confirmed." || log "Hardware OpenGL renderer detected."
            else
                warn "Could not query OpenGL from this session. Run --diagnose inside your desktop session."
            fi
        else
            warn "glxinfo is unavailable; Mesa verification could not run."
        fi
        log "No graphics module was unloaded/reloaded and no desktop service was restarted."
        log "A reboot is not automatic; reboot manually if Intel firmware was newly installed."
    else
        exit "$?"
    fi
    exit 0
fi

[[ "$#" -eq 1 && "$EUID" -eq 0 ]] || fail "Invalid privileged installer invocation."
check_os
command -v apt-get >/dev/null 2>&1 || fail "apt-get was not found."
command -v apt-cache >/dev/null 2>&1 || fail "apt-cache was not found."
find_intel_gpus
((${#INTEL_GPU_PATHS[@]} > 0)) || { show_inventory || true; fail "No Intel PCI GPU found. No packages were installed."; }

log "Intel PCI graphics device(s):"
for i in "${!INTEL_GPU_PATHS[@]}"; do
    printf '  %s | driver: %s\n' "${INTEL_GPU_PATHS[$i]##*/}" "${INTEL_GPU_DRIVERS[$i]}"
done
log "Refreshing APT metadata; no full system upgrade will be run..."
apt-get -o "DPkg::Lock::Timeout=600" update || fail "apt-get update failed. Check Kali repositories/network."

REQUIRED_PACKAGES=(pciutils libgl1-mesa-dri mesa-utils mesa-vulkan-drivers)
OPTIONAL_PACKAGES=(firmware-intel-graphics mesa-va-drivers intel-media-va-driver vainfo vulkan-tools libdrm-intel1)
PACKAGES=()
for package in "${REQUIRED_PACKAGES[@]}"; do
    package_available "$package" || fail "Required package '$package' is unavailable. Check APT repositories."
    PACKAGES+=("$package")
done
for package in "${OPTIONAL_PACKAGES[@]}"; do
    if package_available "$package"; then PACKAGES+=("$package"); else warn "Optional package '$package' is unavailable; skipping it."; fi
done

log "Installing Intel firmware and Mesa components..."
log "APT will wait up to 600 seconds for the dpkg lock. Never delete dpkg lock files."
if ! DEBIAN_FRONTEND=noninteractive apt-get \
    -o "DPkg::Lock::Timeout=600" install -y --no-install-recommends "${PACKAGES[@]}"; then
    fail "APT installation failed. Let any active package manager finish, then rerun."
fi

printf '\nInstalled packages:\n'
for package in "${PACKAGES[@]}"; do
    dpkg-query -W -f='  ${Package} ${Version}\n' "$package" 2>/dev/null || true
done
printf '\nPost-install GPU driver binding:\n'
find_intel_gpus
for i in "${!INTEL_GPU_PATHS[@]}"; do
    printf '  %s | driver: %s\n' "${INTEL_GPU_PATHS[$i]##*/}" "${INTEL_GPU_DRIVERS[$i]}"
    [[ "${INTEL_GPU_DRIVERS[$i]}" == "i915" || "${INTEL_GPU_DRIVERS[$i]}" == "xe" ]] || warn "No i915/xe driver is bound. This installer will not force a live driver reload."
done
log "Installed Intel firmware/Mesa stack. i915/xe kernel drivers are supplied by Linux."
log "This installer does not unload or reload graphics modules, modify bootloader settings, or restart the desktop."
log "A 'VGA compatible controller' label is normal; it does not mean a 3D driver is missing."
log "No automatic reboot will be performed."
