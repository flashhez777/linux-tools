#!/usr/bin/env bash
# FLASH_GRUB_PERFORMANCE_INSTALLER_V2

set -Eeuo pipefail

readonly RAW_BASE="https://raw.githubusercontent.com/flashhez777/linux-tools/main"
readonly SCRIPT_URL="$RAW_BASE/flash-grub-performance-tuner.py"
readonly SCRIPT_MARKER="FLASH_GRUB_PERFORMANCE_TUNER_V1"
readonly INSTALL_PATH="/usr/local/sbin/flash-grub-performance-tuner"

TMP_DIR=""
APPLY_GRUB=1
TIMEOUT=2

log()  { printf '[FLASH][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }

usage() {
    cat <<'USAGE'
FLASH // GRUB Performance Tuner installer

Fully automated install + safe GRUB configuration (default):
  curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-grub-performance-tuner.sh | bash

Options:
  --timeout SECONDS  GRUB menu wait, 1–10 seconds (default: 2).
  --install-only     Install the CLI but do not modify GRUB.
  --help             Show this help.

The default mode installs the CLI, requests sudo authorization, creates the
first-install checksum-verified GRUB backup, applies the profile, validates
the configuration, and runs update-grub. It does NOT reboot automatically.

After installation:
  flash-grub-performance-tuner --status
  sudo flash-grub-performance-tuner --rollback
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
        --timeout)
            (($# >= 2)) || fail "--timeout requires a value from 1 to 10."
            TIMEOUT="$2"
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
log "Downloading the FLASH GRUB Performance Tuner..."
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

sudo -v || fail "Administrator authorization was not granted."
if sudo test -e "$INSTALL_PATH" || sudo test -L "$INSTALL_PATH"; then
    sudo test -f "$INSTALL_PATH" && ! sudo test -L "$INSTALL_PATH" ||
        fail "The installation path exists but is not a regular file; preserving it."
    sudo grep -Fq "FLASH_GRUB_PERFORMANCE_TUNER_V1" "$INSTALL_PATH" ||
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
    log "Automatically applying the safe GRUB menu profile (timeout: ${TIMEOUT}s)..."
    if ! sudo "$INSTALL_PATH" --apply --timeout "$TIMEOUT"; then
        fail "The CLI was installed, but automatic GRUB configuration did not complete. Inspect the error, then retry with: sudo $INSTALL_PATH --apply --timeout $TIMEOUT"
    fi
    log "Automatic GRUB configuration completed successfully."
    sudo "$INSTALL_PATH" --status ||
        warn "GRUB was configured, but the final status report could not be completed."
    log "Reboot when convenient to use the updated boot menu. No reboot was initiated."
else
    log "Install-only mode selected. GRUB was not modified."
    printf 'To apply later: sudo %s --apply --timeout %s\n' "$INSTALL_PATH" "$TIMEOUT"
fi

printf '\nRollback command:\n'
printf '  sudo %s --rollback\n' "$INSTALL_PATH"
