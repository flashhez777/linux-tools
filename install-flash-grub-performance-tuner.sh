#!/usr/bin/env bash
# FLASH_GRUB_PERFORMANCE_INSTALLER_V1

set -Eeuo pipefail

readonly RAW_BASE="https://raw.githubusercontent.com/flashhez777/linux-tools/main"
readonly SCRIPT_URL="$RAW_BASE/flash-grub-performance-tuner.py"
readonly SCRIPT_MARKER="FLASH_GRUB_PERFORMANCE_TUNER_V1"
readonly INSTALL_PATH="/usr/local/sbin/flash-grub-performance-tuner"

TMP_DIR=""

log()  { printf '[FLASH][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }

usage() {
    cat <<'USAGE'
FLASH // GRUB Performance Tuner installer

Install from Kali/Debian as your normal user:
  curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-grub-performance-tuner.sh | bash

After installation:
  flash-grub-performance-tuner --status
  flash-grub-performance-tuner --dry-run
  sudo flash-grub-performance-tuner --apply
  sudo flash-grub-performance-tuner --rollback

The installer only installs the CLI. It does not change GRUB settings or reboot.
USAGE
}

cleanup() {
    if [[ -n "$TMP_DIR" && -d "$TMP_DIR" ]]; then
        rm -rf -- "$TMP_DIR"
    fi
}
trap cleanup EXIT

if [[ $# -gt 0 && ( "$1" == "--help" || "$1" == "-h" ) ]]; then
    usage
    exit 0
fi
[[ "$#" -eq 0 ]] || fail "Unknown option: $1 (use --help)."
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
    sudo grep -Fq "$SCRIPT_MARKER" "$INSTALL_PATH" ||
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
log "The installer did not modify GRUB or reboot the system."
printf '\nNext commands:\n'
printf '  flash-grub-performance-tuner --status\n'
printf '  flash-grub-performance-tuner --dry-run\n'
printf '  sudo flash-grub-performance-tuner --apply\n'
printf '  sudo flash-grub-performance-tuner --rollback\n'
