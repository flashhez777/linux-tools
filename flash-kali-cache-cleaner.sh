#!/usr/bin/env bash
# FLASH // Kali Cache Cleaner
# Conservative cache cleanup for Kali and Debian-family systems.
# FLASH_KALI_CACHE_CLEANER_V1

set -Eeuo pipefail

readonly REPOSITORY_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-cache-cleaner.sh"
readonly SCRIPT_MARKER="FLASH_KALI_CACHE_CLEANER_V1"

DRY_RUN=0
AUTO_APPROVE=0
USER_ONLY=0
APT_CLEAN_ALLOWED=1
TEMP_DIR=""

cleanup_bootstrap() {
    [[ -n "${TEMP_DIR:-}" ]] && rm -rf -- "$TEMP_DIR"
}

log()  { printf '[FLASH][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }

usage() {
    cat <<'USAGE'
FLASH // Kali Cache Cleaner

Safely removes selected regenerable caches from Kali Linux and Debian-family
systems. It does not remove installed packages or personal files.

Usage:
  curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-cache-cleaner.sh | bash
  bash ./flash-kali-cache-cleaner.sh [--dry-run] [--yes]

Options:
  --dry-run   Show cache locations and sizes without deleting anything.
  --yes       Skip the final confirmation prompt.
  --user-only Skip APT cleanup; clean only the logged-in user's allowlisted caches.
  --help      Show this help.

The cleaner targets APT's downloaded package archive and a fixed allowlist of
regenerable directories under ~/.cache. It does not clean browser profiles,
application settings, logs, temporary directories, or installed packages.
Run without --yes first to review the plan.
USAGE
}

parse_arguments() {
    while (($#)); do
        case "$1" in
            --dry-run) DRY_RUN=1 ;;
            --yes) AUTO_APPROVE=1 ;;
            --user-only) USER_ONLY=1 ;;
            --help|-h) usage; exit 0 ;;
            *) fail "Unknown option: $1 (use --help for usage)." ;;
        esac
        shift
    done
}

# Download the current repository copy before doing any work. The marker and
# Bash syntax check catch incomplete or unrelated downloads; HTTPS is enforced.
bootstrap_latest_version() {
    local latest_script
    command -v curl >/dev/null 2>&1 || fail "curl is required to fetch the latest FLASH version."
    command -v mktemp >/dev/null 2>&1 || fail "mktemp is required."

    TEMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/flash-kali-cache-cleaner.XXXXXX")"
    latest_script="$TEMP_DIR/flash-kali-cache-cleaner.sh"
    trap cleanup_bootstrap EXIT

    log "Fetching the latest FLASH Kali Cache Cleaner..."
    curl --fail --location --silent --show-error \
        --retry 3 --retry-delay 2 --connect-timeout 15 --max-time 120 \
        --proto '=https' --tlsv1.2 "$REPOSITORY_URL" --output "$latest_script" \
        || fail "Could not download the latest cleaner. Check the network and retry."

    [[ -s "$latest_script" ]] || fail "The downloaded cleaner is empty."
    grep -Fq "$SCRIPT_MARKER" "$latest_script" || fail "The downloaded file failed its identity check."
    bash -n "$latest_script" || fail "The downloaded cleaner failed Bash syntax validation."

    FLASH_CACHE_CLEANER_INTERNAL=1 bash "$latest_script" "$@"
    local result=$?
    return "$result"
}

if [[ "${FLASH_CACHE_CLEANER_INTERNAL:-0}" != "1" ]]; then
    if [[ "${1:-}" == "--help" || "${1:-}" == "-h" ]]; then
        usage
        exit 0
    fi
    parse_arguments "$@"
    bootstrap_latest_version "$@"
    exit "$?"
fi

parse_arguments "$@"

[[ "$EUID" -ne 0 ]] || fail "Run this script as your normal desktop user, not with sudo or as root. The script requests sudo only for APT cache cleanup."
[[ -n "${HOME:-}" && -d "$HOME" ]] || fail "HOME is missing or does not point to an existing directory."
[[ -r /etc/os-release ]] || fail "Cannot identify the operating system (/etc/os-release is missing)."

# shellcheck disable=SC1091
. /etc/os-release
case "${ID:-}" in
    kali|debian|ubuntu) ;;
    *)
        case " ${ID_LIKE:-} " in
            *" debian "*) ;;
            *) fail "Supported systems are Kali Linux and Debian-family distributions. Detected: ${PRETTY_NAME:-unknown}." ;;
        esac
        ;;
esac

for required_command in du df find sort tail; do
    command -v "$required_command" >/dev/null 2>&1 || fail "Required system command not found: $required_command"
done
command -v apt-get >/dev/null 2>&1 || warn "apt-get was not found; APT cache cleanup will be skipped."

printf '\n============================================================\n'
printf ' FLASH // KALI CACHE CLEANER\n'
printf '============================================================\n'
printf 'System : %s\n' "${PRETTY_NAME:-unknown}"
printf 'User   : %s\n' "${USER:-$(id -un)}"
printf '\nDisk usage before cleanup:\n'
df -hP / "$HOME" 2>/dev/null | awk 'NR == 1 || !seen[$6]++ { print }'

# Keep the deletion surface deliberately small. These locations contain
# generated data that applications can recreate; browser profiles are omitted.
USER_CACHE_TARGETS=(
    "$HOME/.cache/thumbnails"
    "$HOME/.cache/fontconfig"
    "$HOME/.cache/mesa_shader_cache"
    "$HOME/.cache/mesa_shader_cache_db"
    "$HOME/.cache/pip"
    "$HOME/.cache/uv"
    "$HOME/.cache/npm"
    "$HOME/.cache/yarn"
    "$HOME/.cache/go-build"
)

APT_ARCHIVE_DIR="/var/cache/apt/archives"
APT_ARCHIVE_PRESENT=0
if (( !USER_ONLY )) && [[ -d "$APT_ARCHIVE_DIR" ]] && find "$APT_ARCHIVE_DIR" -maxdepth 2 -type f \
    \( -name '*.deb' -o -name '*.udeb' \) -print -quit 2>/dev/null | grep -q .; then
    APT_ARCHIVE_PRESENT=1
fi

printf '\nCache locations selected for cleanup:\n'
TOTAL_TARGETS=0
if [[ -L "$HOME/.cache" ]]; then
    warn "$HOME/.cache is a symbolic link; all user cache cleanup is skipped for safety."
else
    for target in "${USER_CACHE_TARGETS[@]}"; do
        if [[ -L "$target" ]]; then
            warn "Skipping symbolic-link cache target: $target"
        elif [[ -d "$target" ]]; then
            du -sh -- "$target" 2>/dev/null || true
            ((TOTAL_TARGETS += 1))
        fi
    done
fi

if ((APT_ARCHIVE_PRESENT)) && command -v apt-get >/dev/null 2>&1; then
    du -sh -- "$APT_ARCHIVE_DIR" 2>/dev/null || true
    ((TOTAL_TARGETS += 1))
else
    if ((USER_ONLY)); then
        log "User-only mode enabled; APT archives will not be inspected or cleaned."
    else
        log "No cached APT package archives were found (or APT is unavailable)."
    fi
fi

if ((DRY_RUN)); then
    log "Dry-run complete. No files were changed."
    printf '\nLargest directories in your home folder (diagnostic only):\n'
    du -xhd1 "$HOME" 2>/dev/null | sort -h | tail -n 10 || true
    exit 0
fi

if ((TOTAL_TARGETS == 0)); then
    log "No allowlisted cache directories or APT archives were found. Nothing to clean."
    exit 0
fi

printf '\nThe cleaner will only empty the listed cache folders and APT downloaded-package archive.\n'
printf 'Installed packages, browser profiles, documents, downloads, logs, and system settings are not targets.\n'
if ((!AUTO_APPROVE)); then
    [[ -r /dev/tty ]] || fail "No interactive terminal is available. Review with --dry-run, or rerun with --yes to approve cleanup."
    read -r -p "Proceed with cache cleanup? [y/N] " answer </dev/tty
    case "$answer" in
        [yY]|[yY][eE][sS]) ;;
        *) log "Cancelled. No files were changed."; exit 0 ;;
    esac
fi

# Avoid touching APT's archive while another package-management process may
# be modifying it. This check is intentionally conservative.
if command -v pgrep >/dev/null 2>&1; then
    for process_name in apt apt-get dpkg unattended-upgrade; do
        if pgrep -x "$process_name" >/dev/null 2>&1; then
            warn "A package-management process ($process_name) is running; APT cache cleanup will be skipped."
            APT_CLEAN_ALLOWED=0
            break
        fi
    done
else
    warn "pgrep is unavailable; APT cache cleanup will be skipped because package-manager activity cannot be checked."
    APT_CLEAN_ALLOWED=0
fi

printf '\nStarting cleanup...\n'
CLEANED_TARGETS=0
FAILED_TARGETS=0

if [[ ! -L "$HOME/.cache" ]]; then
    for target in "${USER_CACHE_TARGETS[@]}"; do
        if [[ -L "$target" ]]; then
            warn "Skipping symbolic-link cache target: $target"
            continue
        fi
        if [[ -d "$target" ]]; then
            if find "$target" -mindepth 1 -maxdepth 1 -exec rm -rf -- {} +; then
                log "Cleared cache contents: $target"
                ((CLEANED_TARGETS += 1))
            else
                warn "Could not fully clear: $target"
                ((FAILED_TARGETS += 1))
            fi
        fi
    done
fi

if ((APT_ARCHIVE_PRESENT && APT_CLEAN_ALLOWED)) && command -v apt-get >/dev/null 2>&1; then
    if command -v sudo >/dev/null 2>&1; then
        if sudo -v; then
            if sudo apt-get clean && sudo apt-get autoclean; then
                log "Cleared APT's downloaded package archive. No packages were uninstalled."
                ((CLEANED_TARGETS += 1))
            else
                warn "APT cache cleanup reported an error; installed packages were not changed by this script."
                ((FAILED_TARGETS += 1))
            fi
        else
            warn "sudo authorization failed; APT cache cleanup was skipped."
            ((FAILED_TARGETS += 1))
        fi
    else
        warn "sudo is unavailable; APT cache cleanup was skipped."
        ((FAILED_TARGETS += 1))
    fi
fi

printf '\n============================================================\n'
printf ' CLEANUP SUMMARY\n'
printf '============================================================\n'
printf 'Cache targets cleared : %s\n' "$CLEANED_TARGETS"
printf 'Targets with errors   : %s\n' "$FAILED_TARGETS"
printf '\nDisk usage after cleanup:\n'
df -hP / "$HOME" 2>/dev/null | awk 'NR == 1 || !seen[$6]++ { print }'
printf '\nLargest directories in your home folder (diagnostic only):\n'
du -xhd1 "$HOME" 2>/dev/null | sort -h | tail -n 10 || true

if ((FAILED_TARGETS > 0)); then
    warn "Cleanup completed with warnings. Review the messages above."
    exit 1
fi
log "Cleanup completed. Actual space reclaimed depends on the cache files that were present."
