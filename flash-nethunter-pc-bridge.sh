#!/usr/bin/env bash
# Compatibility entry point: use the SSH-free, Termux-free direct ADB bridge.
set -Eeuo pipefail

RAW_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-nethunter-adb-direct.sh"

if ! command -v curl >/dev/null 2>&1; then
  printf '[FLASH NetHunter] curl is required to fetch the direct ADB bridge.\n' >&2
  exit 1
fi

if (( $# > 0 )); then
  exec bash <(curl --proto '=https' --tlsv1.2 --fail --location --silent --show-error --retry 3 "$RAW_URL") "$@"
else
  exec bash <(curl --proto '=https' --tlsv1.2 --fail --location --silent --show-error --retry 3 "$RAW_URL") connect
fi
