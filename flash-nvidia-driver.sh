#!/usr/bin/env bash
# FLASH NVIDIA driver build/staging interface. No live module install is exposed.
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
exec python3 "$ROOT/flash_nvdriver_manager.py" "$@"
