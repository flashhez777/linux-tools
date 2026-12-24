#!/usr/bin/env bash
# FLASH // Kali Cache Cleaner compatibility bootstrap
# FLASH_KALI_CACHE_CLEANER_PYTHON_WRAPPER_V1
#
# All scan, preview, report, and cleanup logic lives in Python. This shell file
# exists only to preserve the established remote Bash-pipe entry point.

set -Eeuo pipefail

readonly RAW_BASE="https://raw.githubusercontent.com/flashhez777/linux-tools/main"
readonly CLI_MODULE="flash_kali_cache_cleaner_cli.py"
readonly CORE_MODULE="flash_kali_cache_cleaner_core.py"

log() { printf '[FLASH][INFO] %s\n' "$*" >&2; }
fail() { printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }

SCRIPT_DIR=""
if [[ -n "${BASH_SOURCE[0]:-}" && -f "${BASH_SOURCE[0]}" ]]; then
    SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
fi

# A checked-out repository or local installation uses its adjacent Python files.
if [[ -n "$SCRIPT_DIR" && -s "$SCRIPT_DIR/$CLI_MODULE" && -s "$SCRIPT_DIR/$CORE_MODULE" ]]; then
    exec python3 "$SCRIPT_DIR/$CLI_MODULE" "$@"
fi

command -v curl >/dev/null 2>&1 || fail "curl is required for the remote bootstrap."
command -v python3 >/dev/null 2>&1 || fail "Python 3 is required."

temp_dir="$(mktemp -d "${TMPDIR:-/tmp}/flash-kali-cleaner-python.XXXXXX")"
cleanup() { rm -rf -- "$temp_dir"; }
trap cleanup EXIT

fetch() {
    local module="$1"
    curl --fail --location --silent --show-error \
        --retry 3 --retry-delay 2 --connect-timeout 15 --max-time 120 \
        -H 'Cache-Control: no-cache' -H 'Pragma: no-cache' \
        --proto '=https' --tlsv1.2 \
        "$RAW_BASE/$module?build=20261223-python1" \
        --output "$temp_dir/$module"
    [[ -s "$temp_dir/$module" ]] || fail "Downloaded Python module is empty: $module"
}

log "Downloading the unified Python cache-cleaner engine..."
fetch "$CLI_MODULE"
fetch "$CORE_MODULE"

grep -Fq 'FLASH_KALI_CACHE_CLEANER_CLI_V1' "$temp_dir/$CLI_MODULE" \
    || fail "Python CLI identity check failed."
grep -Fq 'FLASH_KALI_CACHE_CLEANER_CORE_V1' "$temp_dir/$CORE_MODULE" \
    || fail "Python cache-engine identity check failed."

python3 -m py_compile "$temp_dir/$CLI_MODULE" "$temp_dir/$CORE_MODULE" \
    || fail "Downloaded Python modules failed compilation."

set +e
PYTHONPATH="$temp_dir${PYTHONPATH:+:$PYTHONPATH}" python3 "$temp_dir/$CLI_MODULE" "$@"
status=$?
set -e
exit "$status"
