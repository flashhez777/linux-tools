#!/usr/bin/env bash
# FLASH // Kali Linux Audio Enhancement
# Linux-native audio firmware, ALSA support, and optional EasyEffects setup.
# FLASH_KALI_AUDIO_ENHANCEMENT_V1

set -Eeuo pipefail

readonly REPOSITORY_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-audio-enhancement-kali.sh"
readonly INSTALLER_MARKER="FLASH_KALI_AUDIO_ENHANCEMENT_V1"
readonly PRESET_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-laptop-speaker-clarity.json"
readonly PRESET_SHA256="8587454c63cbf390e92ceb2b99cfec4f40083d6a6285133f3097a8921336fe3d"
readonly APT_DPKG_LOCK_TIMEOUT_SECONDS=600

log()  { printf '[FLASH][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }

usage() {
    cat <<'USAGE'
FLASH // Kali Linux Audio Enhancement

A Linux-native audio setup helper for Kali Linux. It installs suitable ALSA
utilities, UCM profiles, and firmware for detected Intel/Realtek audio
hardware. EasyEffects is installed only when PipeWire is already active.

Quick install (run as your normal desktop user; download fully before execution):
  tmp="$(mktemp)" && curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-audio-enhancement-kali.sh -o "$tmp" && bash "$tmp"; flash_exit_code=$?; rm -f -- "$tmp"; exit "$flash_exit_code"

Diagnostics without installing anything:
  tmp="$(mktemp)" && curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-audio-enhancement-kali.sh -o "$tmp" && bash "$tmp" --diagnose; flash_exit_code=$?; rm -f -- "$tmp"; exit "$flash_exit_code"

Then, when installed, open EasyEffects from the application menu to tune the
Output equalizer and effects for the built-in speakers.

Safety:
  - Does not install Windows drivers, APOs, DLLs, or Dolby binaries.
  - Does not edit APT sources, blacklist kernel modules, reset ALSA mixers,
    rewrite PipeWire/PulseAudio configuration, or force a sound-server switch.
  - Does not run a full system upgrade or reboot automatically.
USAGE
}

fetch_file() {
    local url="$1" destination="$2"
    command -v curl >/dev/null 2>&1 || fail "curl is required. Install it with: sudo apt install curl"
    curl --fail --location --silent --show-error \
        --retry 3 --retry-delay 2 --connect-timeout 15 --max-time 180 \
        --proto '=https' --tlsv1.2 "$url" --output "$destination"
}

install_user_preset() {
    [[ "${PIPEWIRE_ACTIVE:-0}" -eq 1 ]] || return 0
    command -v easyeffects >/dev/null 2>&1 || {
        warn "EasyEffects is not installed; skipping the speaker preset."
        return 0
    }
    command -v sha256sum >/dev/null 2>&1 || {
        warn "sha256sum is missing; refusing to install an unverified speaker preset."
        return 0
    }

    local version major preset_dir preset_tmp preset_target backup_path
    version="$(easyeffects --version 2>/dev/null | grep -oE '[0-9]+\.[0-9]+' | head -n1 || true)"
    major="${version%%.*}"
    if [[ "$major" =~ ^[0-9]+$ ]] && (( major >= 8 )); then
        preset_dir="${XDG_DATA_HOME:-$HOME/.local/share}/easyeffects/output"
    else
        preset_dir="${XDG_CONFIG_HOME:-$HOME/.config}/easyeffects/output"
    fi

    preset_tmp="$TEMP_DIR/flash-laptop-speaker-clarity.json"
    preset_target="$preset_dir/FLASH Laptop Speaker Clarity.json"
    log "Downloading the FLASH speaker clarity preset..."
    if ! fetch_file "$PRESET_URL" "$preset_tmp"; then
        warn "Could not download the speaker preset. EasyEffects remains available without it."
        return 0
    fi
    if ! printf '%s  %s\n' "$PRESET_SHA256" "$preset_tmp" | sha256sum --check --status; then
        warn "The speaker preset failed SHA-256 verification; it was not installed."
        return 0
    fi
    if ! python3 - "$preset_tmp" <<'PYJSON'
import json
import sys
with open(sys.argv[1], encoding="utf-8") as source:
    data = json.load(source)
assert isinstance(data, dict) and isinstance(data.get("output"), dict)
assert isinstance(data["output"].get("equalizer"), dict)
assert data["output"]["equalizer"].get("num-bands") == 10
PYJSON
    then
        warn "The speaker preset structure is invalid; it was not installed."
        return 0
    fi

    mkdir -p -- "$preset_dir"
    if [[ -f "$preset_target" ]] && cmp -s -- "$preset_tmp" "$preset_target"; then
        log "The FLASH speaker preset is already installed and unchanged."
        return 0
    fi
    if [[ -e "$preset_target" ]]; then
        backup_path="$preset_target.bak.$(date -u +%Y%m%dT%H%M%SZ)"
        cp -p -- "$preset_target" "$backup_path"
        log "Existing preset backed up to: $backup_path"
    fi
    install -m 0644 -- "$preset_tmp" "$preset_target"
    log "Installed preset: $preset_target"
}

print_diagnostics() {
    printf '\n============================================================\n'
    printf ' FLASH // AUDIO HARDWARE DIAGNOSTICS\n'
    printf '============================================================\n'
    if [[ -r /etc/os-release ]]; then
        # shellcheck disable=SC1091
        . /etc/os-release
        printf 'OS: %s\n' "${PRETTY_NAME:-unknown}"
    fi
    printf 'Kernel: %s\n' "$(uname -r 2>/dev/null || printf 'unknown')"
    printf '\nDetected audio controllers:\n'
    if command -v lspci >/dev/null 2>&1; then
        lspci -nnk 2>/dev/null | grep -A3 -Ei 'audio device|multimedia audio controller' || true
    else
        printf 'lspci is not installed yet.\n'
    fi
    printf '\nALSA playback devices:\n'
    if command -v aplay >/dev/null 2>&1; then
        aplay -l 2>&1 || true
    else
        printf 'aplay is not installed yet.\n'
    fi
    printf '\nSound server:\n'
    if command -v pactl >/dev/null 2>&1; then
        pactl info 2>/dev/null | grep -E '^(Server Name|Server String|Default Sink):' || true
    elif command -v wpctl >/dev/null 2>&1; then
        wpctl status 2>/dev/null | head -n 35 || true
    else
        printf 'pactl/wpctl is not installed or no user audio session is available.\n'
    fi
    printf '\nLoaded audio modules:\n'
    if command -v lsmod >/dev/null 2>&1; then
        lsmod 2>/dev/null | grep -E '^(snd|soundwire)' || true
    fi
    printf '\n'
}

if [[ "${1:-}" == "--help" || "${1:-}" == "-h" ]]; then
    usage
    exit 0
fi

if [[ "${1:-}" == "--diagnose" ]]; then
    print_diagnostics
    exit 0
fi

if [[ "${1:-}" == "--root-install" ]]; then
    [[ "$#" -eq 1 ]] || fail "Unexpected arguments supplied to the privileged installer."
    [[ "$EUID" -eq 0 ]] || fail "Internal error: --root-install must be run as root."
else
    [[ "$#" -eq 0 ]] || fail "Unsupported argument: $1"
    [[ "$EUID" -ne 0 ]] || fail "Run this installer as your normal desktop user, not with sudo."

    TEMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/flash-audio-enhancement.XXXXXX")"
    cleanup() { rm -rf -- "$TEMP_DIR"; }
    trap cleanup EXIT

    LATEST_SCRIPT="$TEMP_DIR/flash-audio-enhancement-kali.sh"
    log "Downloading the latest FLASH Audio Enhancement installer..."
    fetch_file "$REPOSITORY_URL" "$LATEST_SCRIPT"
    [[ -s "$LATEST_SCRIPT" ]] || fail "The downloaded installer is empty."
    grep -Fq "$INSTALLER_MARKER" "$LATEST_SCRIPT" || fail "The downloaded file failed its installer identity check."
    bash -n "$LATEST_SCRIPT" || fail "The downloaded installer failed Bash syntax validation."

    PIPEWIRE_ACTIVE=0
    if command -v pactl >/dev/null 2>&1; then
        if pactl info 2>/dev/null | grep -qi 'PipeWire'; then
            PIPEWIRE_ACTIVE=1
        fi
    fi
    if [[ "$PIPEWIRE_ACTIVE" -eq 0 ]] && command -v systemctl >/dev/null 2>&1; then
        if systemctl --user is-active --quiet pipewire.service 2>/dev/null && \
           systemctl --user is-active --quiet pipewire-pulse.service 2>/dev/null; then
            PIPEWIRE_ACTIVE=1
        fi
    fi

    command -v sudo >/dev/null 2>&1 || fail "sudo is required. Run this from an administrator-capable desktop account."
    log "Requesting administrator privileges for APT package installation..."
    sudo -v
    sudo env FLASH_AUDIO_PIPEWIRE_ACTIVE="$PIPEWIRE_ACTIVE" bash "$LATEST_SCRIPT" --root-install
    INSTALL_STATUS=$?
    if [[ "$INSTALL_STATUS" -eq 0 ]]; then
        printf '\n'
        log "Installation phase finished. No audio service was restarted and no reboot was forced."
        if [[ "$PIPEWIRE_ACTIVE" -eq 1 ]]; then
            install_user_preset
            log "Open EasyEffects > Output > Presets > FLASH Laptop Speaker Clarity."
        else
            warn "PipeWire was not active in your desktop session. The installer left your current sound server unchanged and did not install EasyEffects."
            warn "Use the diagnostics command after confirming your desktop audio stack."
        fi
        log "A reboot may be useful after a firmware package was newly installed."
    fi
    exit "$INSTALL_STATUS"
fi

[[ "$EUID" -eq 0 ]] || fail "Internal error: root privileges are required for APT installation."
[[ "${FLASH_AUDIO_PIPEWIRE_ACTIVE:-0}" =~ ^[01]$ ]] || fail "Invalid PipeWire detection state."
[[ -r /etc/os-release ]] || fail "Cannot identify the Linux distribution (/etc/os-release is missing)."
# shellcheck disable=SC1091
. /etc/os-release
case "${ID:-}" in
    kali|debian|ubuntu) ;;
    *)
        case " ${ID_LIKE:-} " in
            *" debian "*) ;;
            *) fail "This installer supports Kali Linux and Debian-family distributions. Detected: ${PRETTY_NAME:-unknown}." ;;
        esac
        ;;
esac

command -v apt-get >/dev/null 2>&1 || fail "apt-get was not found."
command -v apt-cache >/dev/null 2>&1 || fail "apt-cache was not found."

package_available() {
    local candidate
    candidate="$(apt-cache policy "$1" 2>/dev/null | awk '/Candidate:/ {print $2; exit}')"
    [[ -n "$candidate" && "$candidate" != "(none)" ]]
}

log "Refreshing APT metadata (no full system upgrade will be run)..."
if ! apt-get update; then
    fail "apt-get update failed. Check Kali repository connectivity and try again."
fi

# Identify the actual PCI audio controller. The kernel supplies the driver;
# firmware packages are added only where the detected controller needs them.
AUDIO_DEVICES=""
if command -v lspci >/dev/null 2>&1; then
    AUDIO_DEVICES="$(lspci -nn 2>/dev/null | grep -Ei 'audio device|multimedia audio controller' || true)"
else
    # PCI class 0x0401/0x0403 covers common multimedia/audio controllers.
    for device in /sys/bus/pci/devices/*; do
        [[ -r "$device/class" && -r "$device/vendor" && -r "$device/device" ]] || continue
        device_class="$(<"$device/class")"
        [[ "$device_class" == 0x0401* || "$device_class" == 0x0403* ]] || continue
        vendor_id="$(<"$device/vendor")"
        device_id="$(<"$device/device")"
        AUDIO_DEVICES+="${device##*/} Audio controller [${vendor_id#0x}:${device_id#0x}]\n"
    done
fi

log "Detected audio controller(s):"
if [[ -n "$AUDIO_DEVICES" ]]; then
    printf '%s\n' "$AUDIO_DEVICES"
else
    warn "No PCI audio controller was identified. Installing common ALSA tools only."
fi

PACKAGES=(alsa-utils alsa-ucm-conf pciutils pavucontrol)
if [[ "$FLASH_AUDIO_PIPEWIRE_ACTIVE" -eq 1 ]]; then
    PACKAGES+=(pipewire-audio easyeffects)
else
    log "PipeWire is not active in the detected desktop session; EasyEffects will not be installed or enabled."
fi

if grep -Eqi '\[8086:[[:xdigit:]]{4}\]' <<<"$AUDIO_DEVICES"; then
    log "Intel audio controller detected; checking Intel audio firmware packages..."
    for package in firmware-sof-signed firmware-intel-sound; do
        if package_available "$package"; then
            PACKAGES+=("$package")
        else
            warn "$package is unavailable from the currently configured repositories; skipping it."
        fi
    done
fi

if grep -Eqi '\[10ec:[[:xdigit:]]{4}\]' <<<"$AUDIO_DEVICES"; then
    log "Realtek audio controller detected; checking Realtek firmware..."
    if package_available firmware-realtek; then
        PACKAGES+=(firmware-realtek)
    else
        warn "firmware-realtek is unavailable from the currently configured repositories; skipping it."
    fi
fi

# Remove duplicate package names while preserving order.
UNIQUE_PACKAGES=()
for package in "${PACKAGES[@]}"; do
    found=0
    for existing in "${UNIQUE_PACKAGES[@]}"; do
        if [[ "$existing" == "$package" ]]; then
            found=1
            break
        fi
    done
    [[ "$found" -eq 1 ]] || UNIQUE_PACKAGES+=("$package")
done

AVAILABLE_PACKAGES=()
for package in "${UNIQUE_PACKAGES[@]}"; do
    if package_available "$package"; then
        AVAILABLE_PACKAGES+=("$package")
    else
        case "$package" in
            alsa-utils|alsa-ucm-conf|pciutils)
                fail "Required package '$package' is not available. Check the Kali repository configuration."
                ;;
            *)
                warn "Optional package '$package' is unavailable; skipping it."
                ;;
        esac
    fi
done

log "Installing Linux audio packages: ${AVAILABLE_PACKAGES[*]}"
log "Waiting up to ${APT_DPKG_LOCK_TIMEOUT_SECONDS} seconds for the dpkg lock if another package manager is active..."
if ! DEBIAN_FRONTEND=noninteractive apt-get \
    -o "DPkg::Lock::Timeout=${APT_DPKG_LOCK_TIMEOUT_SECONDS}" \
    install -y --no-install-recommends "${AVAILABLE_PACKAGES[@]}"; then
    fail "APT could not install the requested audio packages. If the dpkg lock wait expired, let the active apt/dpkg/unattended-upgrades process finish and rerun. Never delete dpkg lock files. No audio configuration was rewritten."
fi

printf '\n'
log "Installed package versions:"
for package in "${AVAILABLE_PACKAGES[@]}"; do
    dpkg-query -W -f='  ${Package} ${Version}\n' "$package" 2>/dev/null || true
done

printf '\n'
log "Post-install audio inventory:"
if command -v lspci >/dev/null 2>&1; then
    lspci -nnk 2>/dev/null | grep -A3 -Ei 'audio device|multimedia audio controller' || true
fi
if command -v aplay >/dev/null 2>&1; then
    aplay -l 2>&1 || true
fi

printf '\n'
log "No kernel modules were blacklisted, no mixer values were reset, and no audio services were restarted."
log "If firmware was newly installed, reboot once when convenient so the kernel can load it."
