#!/usr/bin/env bash
# FLASH // ThinkPad Battery & Power Manager
# Self-updating Kali/Debian installer; default charge policy: start 85%, stop 88%.
# FLASH_THINKPAD_BATTERY_MANAGER_V1

set -Eeuo pipefail

readonly REPOSITORY_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/thinkpad-battery-manager.sh"
readonly START_THRESHOLD=85
readonly STOP_THRESHOLD=88
readonly TLP_CONFIG="/etc/tlp.conf"

log()  { printf '[FLASH][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }

usage() {
    cat <<'USAGE'
FLASH // ThinkPad Battery & Power Manager

Run as your normal user. The script downloads the latest repository version,
validates it, requests sudo, installs TLP, and configures the 85% / 88% policy.

Quick install:
  curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/thinkpad-battery-manager.sh | bash

Diagnostics after installation:
  sudo tlp-stat -b
  sudo tlp-stat -s
USAGE
}

fetch_file() {
    local url="$1" destination="$2"
    if command -v curl >/dev/null 2>&1; then
        curl --fail --location --silent --show-error \
            --retry 3 --retry-delay 2 --connect-timeout 15 --max-time 180 \
            --proto '=https' --tlsv1.2 "$url" --output "$destination"
    elif command -v wget >/dev/null 2>&1; then
        wget --https-only --tries=3 --timeout=30 --output-document="$destination" "$url"
    else
        fail "Neither curl nor wget is installed. Install one and run this installer again."
    fi
}

# Every normal invocation refreshes itself from the repository before elevation.
# This also works when the script is piped directly to Bash from GitHub.
if [[ "${1:-}" == "--help" || "${1:-}" == "-h" ]]; then
    usage
    exit 0
fi

if [[ "${1:-}" != "--root-install" ]]; then
    [[ "$#" -eq 0 ]] || fail "Unsupported argument: $1"

    TEMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/flash-thinkpad-battery.XXXXXX")"
    cleanup() { rm -rf "$TEMP_DIR"; }
    trap cleanup EXIT

    LATEST_SCRIPT="$TEMP_DIR/thinkpad-battery-manager.sh"
    log "Downloading the latest ThinkPad Battery Manager from linux-tools..."
    fetch_file "$REPOSITORY_URL" "$LATEST_SCRIPT"
    [[ -s "$LATEST_SCRIPT" ]] || fail "The downloaded installer is empty."
    grep -Fq 'FLASH_THINKPAD_BATTERY_MANAGER_V1' "$LATEST_SCRIPT" || fail "The downloaded file did not pass the installer identity check."
    bash -n "$LATEST_SCRIPT" || fail "The downloaded installer failed Bash syntax validation."

    if [[ "$EUID" -ne 0 ]]; then
        command -v sudo >/dev/null 2>&1 || fail "sudo is required. Run this from an administrator-capable user account."
        log "Requesting administrator privileges..."
        sudo -v
        sudo bash "$LATEST_SCRIPT" --root-install
    else
        bash "$LATEST_SCRIPT" --root-install
    fi
    exit "$?"
fi

[[ "$EUID" -eq 0 ]] || fail "Internal error: --root-install must be run as root."
[[ "$#" -eq 1 ]] || fail "Unexpected arguments supplied to the privileged installer."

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
command -v systemctl >/dev/null 2>&1 || fail "systemctl was not found; this installer requires systemd."
command -v modprobe >/dev/null 2>&1 || fail "modprobe is missing; install the kmod package and retry."

SYSTEM_VENDOR="$(cat /sys/class/dmi/id/sys_vendor 2>/dev/null || true)"
PRODUCT_NAME="$(cat /sys/class/dmi/id/product_name 2>/dev/null || true)"
if [[ "$SYSTEM_VENDOR" != *Lenovo* && "$SYSTEM_VENDOR" != *IBM* ]]; then
    warn "DMI vendor is '${SYSTEM_VENDOR:-unknown}', not Lenovo/IBM. Continuing only if ThinkPad ACPI battery controls are exposed."
fi

log "Refreshing APT package metadata..."
apt-get update

log "Installing TLP laptop power management..."
DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends tlp

log "Loading the ThinkPad ACPI driver..."
if ! modprobe thinkpad_acpi; then
    if ! compgen -G '/sys/class/power_supply/BAT*/charge_control_end_threshold' >/dev/null; then
        fail "thinkpad_acpi could not be loaded and no battery charge-threshold interface is exposed. Check the laptop model, BIOS/UEFI settings, and kernel support."
    fi
    warn "modprobe reported an error, but the battery charge-control interface is already present. Continuing."
fi

# Discover all battery packs that expose both threshold controls. TLP's standard
# ThinkPad configuration keys are BAT0 and BAT1, so unknown names are not guessed.
shopt -s nullglob
BATTERY_PATHS=(/sys/class/power_supply/BAT*)
SUPPORTED_BATTERIES=()
for battery_path in "${BATTERY_PATHS[@]}"; do
    battery_name="${battery_path##*/}"
    if [[ ! "$battery_name" =~ ^BAT([01])$ ]]; then
        warn "Skipping ${battery_name}: TLP's ThinkPad battery qualifier cannot be inferred safely."
        continue
    fi
    if [[ -e "$battery_path/charge_control_start_threshold" && -e "$battery_path/charge_control_end_threshold" ]]; then
        SUPPORTED_BATTERIES+=("$battery_name")
    else
        warn "${battery_name} does not expose both charge threshold controls."
    fi
done

((${#SUPPORTED_BATTERIES[@]} > 0)) || {
    printf '\n'
    warn "No supported ThinkPad battery threshold interface was found."
    command -v tlp-stat >/dev/null 2>&1 && tlp-stat -b || true
    fail "The 88% battery ceiling cannot be configured on this kernel/firmware combination. No threshold configuration was written."
}

# Warn about competing power managers, but never disable or remove user services.
CONFLICTS=()
for service in \
    power-profiles-daemon.service \
    auto-cpufreq.service \
    intel-lpmd.service \
    tuned.service \
    laptop-mode.service; do
    if systemctl is-active --quiet "$service" 2>/dev/null; then
        CONFLICTS+=("$service")
    fi
done
if ((${#CONFLICTS[@]} > 0)); then
    warn "Other power-management services are active: ${CONFLICTS[*]}"
    warn "TLP and these services may overwrite overlapping power settings. They have been left untouched. Review the conflict before relying on TLP's power tuning."
fi

# Back up the current user config, then replace only threshold assignments and
# this script's previous managed block. Other TLP settings/comments are retained.
install -d -m 0755 "$(dirname "$TLP_CONFIG")"
if [[ -f "$TLP_CONFIG" ]]; then
    BACKUP="${TLP_CONFIG}.bak.$(date +%Y%m%d-%H%M%S)"
    cp -a "$TLP_CONFIG" "$BACKUP"
    log "Backed up the existing TLP config to: $BACKUP"
else
    : > "$TLP_CONFIG"
    chmod 0644 "$TLP_CONFIG"
fi

TMP_CONFIG="$(mktemp "${TLP_CONFIG}.XXXXXX")"
trap 'rm -f "$TMP_CONFIG"' EXIT
awk '
    $0 == "# BEGIN FLASH THINKPAD BATTERY MANAGER" { inside=1; next }
    $0 == "# END FLASH THINKPAD BATTERY MANAGER"   { inside=0; next }
    inside { next }
    /^[[:space:]]*START_CHARGE_THRESH_BAT[01][[:space:]]*=/ { next }
    /^[[:space:]]*STOP_CHARGE_THRESH_BAT[01][[:space:]]*=/  { next }
    { print }
' "$TLP_CONFIG" > "$TMP_CONFIG"

{
    printf '\n# BEGIN FLASH THINKPAD BATTERY MANAGER\n'
    printf '# Resume charging below %s%%; stop charging at %s%%.\n' "$START_THRESHOLD" "$STOP_THRESHOLD"
    for battery_name in "${SUPPORTED_BATTERIES[@]}"; do
        printf 'START_CHARGE_THRESH_%s=%s\n' "$battery_name" "$START_THRESHOLD"
        printf 'STOP_CHARGE_THRESH_%s=%s\n' "$battery_name" "$STOP_THRESHOLD"
    done
    printf '# END FLASH THINKPAD BATTERY MANAGER\n'
} >> "$TMP_CONFIG"

chmod 0644 "$TMP_CONFIG"
mv "$TMP_CONFIG" "$TLP_CONFIG"
trap - EXIT

log "Enabling TLP's systemd boot/shutdown service..."
systemctl enable tlp.service
if ! systemctl is-enabled --quiet tlp.service; then
    fail "TLP's systemd service could not be enabled. Battery thresholds may not be restored after reboot."
fi

# TLP ships a systemd-sleep hook that reapplies settings after suspend/resume.
# It is installed by the TLP package; do not create a duplicate custom daemon.
TLP_SLEEP_HOOK=""
for candidate in /usr/lib/systemd/system-sleep/tlp /lib/systemd/system-sleep/tlp; do
    if [[ -x "$candidate" ]]; then
        TLP_SLEEP_HOOK="$candidate"
        break
    fi
done
if [[ -n "$TLP_SLEEP_HOOK" ]]; then
    log "TLP suspend/resume automation detected: $TLP_SLEEP_HOOK"
else
    warn "TLP's systemd-sleep hook was not found. Boot automation is enabled, but automatic reapplication after suspend/resume could not be verified."
fi

log "Applying TLP settings and battery thresholds..."
if ! tlp start; then
    warn "TLP could not apply the configuration. The config has been saved, but the live battery values may not have changed."
    tlp-stat -b || true
    fail "TLP start failed. Review the diagnostic output above."
fi

printf '\n============================================================\n'
printf ' FLASH // THINKPAD BATTERY & POWER MANAGER\n'
printf '============================================================\n'
printf 'Laptop model         : %s\n' "${PRODUCT_NAME:-unknown}"
printf 'Battery devices      : %s\n' "${SUPPORTED_BATTERIES[*]}"
printf 'Start charging below : %s%%\n' "$START_THRESHOLD"
printf 'Stop charging at     : %s%%\n' "$STOP_THRESHOLD"
printf 'TLP boot service     : %s\n' "$(systemctl is-enabled tlp.service 2>/dev/null || printf 'not enabled')"
if [[ -n "$TLP_SLEEP_HOOK" ]]; then
    printf 'Suspend/resume hook  : installed\n'
else
    printf 'Suspend/resume hook  : not detected\n'
fi

THRESHOLD_MISMATCH=0
for battery_name in "${SUPPORTED_BATTERIES[@]}"; do
    battery_path="/sys/class/power_supply/${battery_name}"
    LIVE_START="$(cat "$battery_path/charge_control_start_threshold" 2>/dev/null || printf 'unavailable')"
    LIVE_STOP="$(cat "$battery_path/charge_control_end_threshold" 2>/dev/null || printf 'unavailable')"
    printf '\n%s live start threshold : %s%%\n' "$battery_name" "$LIVE_START"
    printf '%s live stop threshold  : %s%%\n' "$battery_name" "$LIVE_STOP"
    [[ "$LIVE_START" == "$START_THRESHOLD" && "$LIVE_STOP" == "$STOP_THRESHOLD" ]] || THRESHOLD_MISMATCH=1
done

printf '\nTLP status:\n'
tlp-stat -s || true

if ((THRESHOLD_MISMATCH)); then
    warn "At least one live threshold differs from the requested value. The EC/firmware may round values or may not support this exact limit. Inspect 'sudo tlp-stat -b'."
else
    log "The battery controller reports the requested 85% / 88% thresholds."
fi

printf '\nUseful commands:\n'
printf '  sudo tlp-stat -b       # battery health and threshold diagnostics\n'
printf '  sudo tlp-stat -s       # TLP status\n'
printf '  sudo tlp-stat -c       # effective TLP configuration\n'
printf '  sudo tlp bat           # manually apply battery profile\n'
printf '  sudo tlp ac            # manually apply AC profile\n'
printf '\nNOTE: An 88%% ceiling does not discharge a battery already above 88%%.\n'
printf 'Unplug AC and let the battery fall below 85%%; charging should resume\n'
printf 'and stop again at 88%%.\n\n'
