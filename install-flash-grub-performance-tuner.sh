#!/usr/bin/env bash
# FLASH_GRUB_PERFORMANCE_INSTALLER_V5

set -Eeuo pipefail

readonly RAW_BASE="https://raw.githubusercontent.com/flashhez777/linux-tools/main"
readonly SCRIPT_URL="$RAW_BASE/flash-grub-performance-tuner.py?flash_cache=grub-tuner-v3"
readonly SUITE_URL="$RAW_BASE/flash-performance-suite-install.sh?flash_cache=grub-suite-v4"
readonly SCRIPT_MARKER="FLASH_GRUB_PERFORMANCE_TUNER_V3"
readonly SUITE_MARKER="FLASH_PERFORMANCE_SUITE_INSTALLER_V4"
readonly INSTALL_PATH="/usr/local/sbin/flash-grub-performance-tuner"

TMP_DIR=""
APPLY_GRUB=1
INSTALL_HARDWARE_SUITE=1
TIMEOUT=2
PROFILE=gaming

log()  { printf '[FLASH][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }

usage() {
    cat <<'USAGE'
FLASH // GRUB + Hardware Performance Setup

Fully automated boot and hardware setup (default):
  curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-grub-performance-tuner.sh | bash

Options:
  --timeout SECONDS  GRUB menu wait, 1–10 seconds (default: 2).
  --profile NAME     balanced, gaming, latency or throughput (default: gaming).
  --install-only     Install the CLI and hardware services without changing GRUB.
  --grub-only        Configure GRUB only; skip the runtime CPU/RAM/GPU suite.
  --help             Show this help.

The default mode:
  1. Validates and installs the FLASH GRUB tuner.
  2. Backs up /etc/default/grub and applies the selected CPU/preemption profile
     when the running kernel and detected CPU expose a supported control.
  3. Installs the adaptive CPU/RAM/swap service for automatic boot startup.
  4. Detects Intel, AMD and NVIDIA display controllers and installs the
     cross-vendor FLASH Graphics Control Center when supported.
  5. Preserves existing CPU power managers; no TLP/PPD/tuned takeover.
  6. Skips optional ThinkPad charge-threshold changes.

It never unlocks BIOS/UEFI locks, forces undocumented clocks, allocates fake
VRAM, disables thermal protections or security mitigations, or reboots.
Use --grub-only to limit the installation to GRUB.
USAGE
}

cleanup() {
    if [[ -n "$TMP_DIR" && -d "$TMP_DIR" ]]; then
        rm -rf -- "$TMP_DIR"
    fi
}
trap cleanup EXIT

while (($#)); do
    case "$1" in
        --help|-h)
            usage
            exit 0
            ;;
        --install-only)
            APPLY_GRUB=0
            ;;
        --grub-only)
            INSTALL_HARDWARE_SUITE=0
            ;;
        --timeout)
            (($# >= 2)) || fail "--timeout requires a value from 1 to 10."
            TIMEOUT="$2"
            shift
            ;;
        --profile)
            (($# >= 2)) || fail "--profile requires balanced, gaming, latency or throughput."
            PROFILE="$2"
            shift
            ;;
        *)
            fail "Unknown option: $1 (use --help)."
            ;;
    esac
    shift
done

[[ "$TIMEOUT" =~ ^([1-9]|10)$ ]] ||
    fail "--timeout must be a whole number between 1 and 10 seconds."
case "$PROFILE" in
    balanced|gaming|latency|throughput) ;;
    *) fail "--profile must be balanced, gaming, latency or throughput." ;;
esac

[[ "$EUID" -ne 0 ]] || fail "Run the installer as your normal user, not with sudo."
[[ -r /etc/os-release ]] || fail "Cannot identify the operating system."
# shellcheck disable=SC1091
. /etc/os-release
case "$ID" in
    kali|debian|ubuntu) ;;
    *) fail "Kali Linux or a Debian-family distribution is required. Detected: $PRETTY_NAME." ;;
esac
command -v curl >/dev/null 2>&1 || fail "curl is required. Install it with: sudo apt install curl"
command -v python3 >/dev/null 2>&1 || fail "Python 3 is required."
command -v sudo >/dev/null 2>&1 || fail "sudo is required to install into /usr/local/sbin."

TMP_DIR="$(mktemp -d /tmp/flash-grub-tuner.XXXXXX)"
log "Downloading and validating the FLASH GRUB Performance Tuner..."
curl --fail --location --silent --show-error \
    --retry 3 --retry-delay 2 --connect-timeout 15 --max-time 180 \
    --proto '=https' --tlsv1.2 \
    -H 'Cache-Control: no-cache' -H 'Pragma: no-cache' \
    "$SCRIPT_URL" --output "$TMP_DIR/flash-grub-performance-tuner.py" ||
    fail "Could not download the tuner."

[[ -s "$TMP_DIR/flash-grub-performance-tuner.py" ]] || fail "Downloaded tuner is empty."
grep -Fq "$SCRIPT_MARKER" "$TMP_DIR/flash-grub-performance-tuner.py" ||
    fail "Downloaded tuner failed its identity check."
python3 -m py_compile "$TMP_DIR/flash-grub-performance-tuner.py" ||
    fail "Downloaded tuner failed Python syntax validation."
python3 "$TMP_DIR/flash-grub-performance-tuner.py" --help >/dev/null ||
    fail "Downloaded tuner command-line validation failed."

if (( INSTALL_HARDWARE_SUITE )); then
    log "Downloading and validating the unified hardware performance suite..."
    curl --fail --location --silent --show-error \
        --retry 3 --retry-delay 2 --connect-timeout 15 --max-time 180 \
        --proto '=https' --tlsv1.2 \
        -H 'Cache-Control: no-cache' -H 'Pragma: no-cache' \
        "$SUITE_URL" --output "$TMP_DIR/flash-performance-suite-install.sh" ||
        fail "Could not download the hardware performance suite."
    [[ -s "$TMP_DIR/flash-performance-suite-install.sh" ]] ||
        fail "Downloaded hardware suite is empty."
    grep -Fq "$SUITE_MARKER" "$TMP_DIR/flash-performance-suite-install.sh" ||
        fail "Downloaded hardware suite failed its identity check."
    bash -n "$TMP_DIR/flash-performance-suite-install.sh" ||
        fail "Hardware suite failed Bash syntax validation."
fi

sudo -v || fail "Administrator authorization was not granted."
if sudo test -e "$INSTALL_PATH" || sudo test -L "$INSTALL_PATH"; then
    sudo test -f "$INSTALL_PATH" && ! sudo test -L "$INSTALL_PATH" ||
        fail "The installation path exists but is not a regular file; preserving it."
    sudo grep -Eq 'FLASH_GRUB_PERFORMANCE_TUNER_V(1|2|3)' "$INSTALL_PATH" ||
        fail "An unrecognized file already exists at $INSTALL_PATH; preserving it."
fi
sudo test ! -e "$INSTALL_PATH.new" && ! sudo test -L "$INSTALL_PATH.new" ||
    fail "A staging file already exists at $INSTALL_PATH.new; preserving it."

sudo install -o root -g root -m 0755 \
    "$TMP_DIR/flash-grub-performance-tuner.py" "$INSTALL_PATH.new" ||
    fail "Could not stage the tuner in /usr/local/sbin."
sudo mv -f -- "$INSTALL_PATH.new" "$INSTALL_PATH" ||
    fail "Could not activate the installed tuner."

log "Installed: $INSTALL_PATH"

if (( APPLY_GRUB )); then
    log "Applying GRUB profile '$PROFILE' (menu timeout: $TIMEOUT seconds)..."
    if ! sudo "$INSTALL_PATH" --apply --timeout "$TIMEOUT" --profile "$PROFILE"; then
        fail "The CLI was installed, but automatic GRUB configuration did not complete. Inspect the error, then retry with: sudo $INSTALL_PATH --apply --timeout $TIMEOUT"
    fi
    log "GRUB menu configuration completed with the selected supported kernel profile."
else
    log "Install-only mode selected. GRUB was not modified."
fi

if (( INSTALL_HARDWARE_SUITE )); then
    log "Installing adaptive CPU/RAM/swap tuning and the supported graphics control center..."
    log "Existing CPU power managers are preserved; ThinkPad charge thresholds are not modified."
    if ! bash "$TMP_DIR/flash-performance-suite-install.sh" \
        --respect-power-managers --skip-thinkpad-battery; then
        fail "The GRUB tuner is installed and the menu step (when selected) completed, but the hardware suite did not finish. Inspect the suite error and rerun this installer."
    fi
    log "Hardware performance services and available graphics controls are installed."
else
    log "GRUB-only mode selected. Runtime CPU/RAM/GPU services were not changed."
fi

sudo "$INSTALL_PATH" --status ||
    warn "The tuner is installed, but the final GRUB status report could not be completed."
if (( INSTALL_HARDWARE_SUITE )); then
    sudo "$INSTALL_PATH" --hardware ||
        warn "Hardware setup completed, but the read-only hardware report could not be completed."
fi

log "Reboot when convenient. GRUB changes and systemd services are prepared; no reboot was initiated."
printf '\nUseful commands:\n'
printf '  sudo flash-grub-performance-tuner --hardware\n'
printf '  sudo flash-performance-tuner status\n'
printf '  sudo systemctl status flash-performance-tuner\n'
printf '  sudo journalctl -u flash-performance-tuner -f\n'
printf '\nRollback GRUB configuration:\n'
printf '  sudo %s --rollback\n' "$INSTALL_PATH"
