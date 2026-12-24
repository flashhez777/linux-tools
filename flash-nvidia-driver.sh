#!/usr/bin/env bash
# FLASH NVIDIA driver inventory, build/staging, and guarded secondary-dGPU installer.
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
exec python3 "$ROOT/flash_nvdriver_manager.py" "$@"
