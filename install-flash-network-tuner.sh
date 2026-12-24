#!/usr/bin/env bash
# FLASH_NETWORK_ADAPTER_TUNER_INSTALLER_V1
set -Eeuo pipefail

readonly RAW_BASE="https://raw.githubusercontent.com/flashhez777/linux-tools/main"
readonly BUNDLE_SHA256="7990a0a806bb730c3326cb8f4b747c2f0243a1bda2ec92ed38faaaaf6c9ee222"
readonly BUNDLE_PATH="assets/flash-network-adapter-tuner.tar.xz"
TMP_DIR=""

log(){ printf '[FLASH][NETWORK][INFO] %s\n' "$*"; }
fail(){ printf '[FLASH][NETWORK][ERROR] %s\n' "$*" >&2; exit 1; }
cleanup(){ [[ -z "$TMP_DIR" || ! -d "$TMP_DIR" ]] || rm -rf -- "$TMP_DIR"; }
trap cleanup EXIT

[[ "$EUID" -eq 0 ]] || fail "Run with sudo: curl ... | sudo bash"
[[ -r /etc/os-release ]] || fail "Cannot identify this operating system."
# shellcheck disable=SC1091
. /etc/os-release
case " ${ID:-} ${ID_LIKE:-} " in *kali*|*debian*|*ubuntu*) ;; *) fail "Kali/Debian-family distributions are required. Detected: ${PRETTY_NAME:-unknown}." ;; esac
for command_name in curl tar sha256sum; do
  command -v "$command_name" >/dev/null 2>&1 || fail "$command_name is required."
done
if ! command -v xz >/dev/null 2>&1; then
  command -v apt-get >/dev/null 2>&1 || fail "xz is missing and APT is unavailable."
  export DEBIAN_FRONTEND=noninteractive
  apt-get update
  apt-get install -y --no-install-recommends xz-utils
fi

TMP_DIR="$(mktemp -d /tmp/flash-network-bootstrap.XXXXXX)"
log "Downloading the pinned FLASH Network Adapter Tuner bundle..."
curl --fail --location --silent --show-error --retry 3 --retry-delay 2 \
  --connect-timeout 15 --max-time 180 --proto '=https' --tlsv1.2 \
  "$RAW_BASE/$BUNDLE_PATH" --output "$TMP_DIR/flash-network-adapter-tuner.tar.xz"
[[ -s "$TMP_DIR/flash-network-adapter-tuner.tar.xz" ]] || fail "Downloaded bundle is empty."
printf '%s  %s\n' "$BUNDLE_SHA256" "$TMP_DIR/flash-network-adapter-tuner.tar.xz" | sha256sum --check --status || fail "Downloaded bundle SHA-256 verification failed."
EXPECTED_MEMBERS=$'docs/FLASH-NETWORK-ADAPTER-TUNER.md\nflash-network-tuner.py\nsetup-flash-network-tuner.sh\nsystemd/flash-network-tuner.service\nsystemd/flash-network-tuner.timer\ntests/test_flash_network_tuner.py\ntests/test_flash_network_tuner_install.py'
ACTUAL_MEMBERS="$(tar -tJf "$TMP_DIR/flash-network-adapter-tuner.tar.xz" | LC_ALL=C sort)"
[[ "$ACTUAL_MEMBERS" == "$(printf '%s\n' "$EXPECTED_MEMBERS" | LC_ALL=C sort)" ]] || fail "Bundle contains unexpected paths."
tar -xJf "$TMP_DIR/flash-network-adapter-tuner.tar.xz" -C "$TMP_DIR" --no-same-owner --no-same-permissions || fail "Could not extract the verified bundle."
[[ -f "$TMP_DIR/setup-flash-network-tuner.sh" && ! -L "$TMP_DIR/setup-flash-network-tuner.sh" ]] || fail "Setup script is missing or unsafe."
log "Bundle verified. Installing dependencies, applying the profile and configuring the service..."
bash "$TMP_DIR/setup-flash-network-tuner.sh" "$@"
