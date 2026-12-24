#!/data/data/com.termux/files/usr/bin/bash
# FLASH Magisk Termux bootstrap. Downloads the official app and verifies existing root.
# Initial root installation remains device-specific; this script never flashes partitions.
set -Eeuo pipefail

APP_NAME='FLASH Magisk Termux Setup'
VERSION='1.0.0'
API='https://api.github.com/repos/topjohnwu/Magisk/releases/latest'
CACHE="$HOME/.cache/flash-magisk-termux"

info() { printf '[INFO] %s\n' "$*"; }
ok()   { printf '[ OK ] %s\n' "$*"; }
warn() { printf '[WARN] %s\n' "$*" >&2; }
err()  { printf '[ERROR] %s\n' "$*" >&2; }

usage() {
cat <<'EOF'
FLASH Magisk Termux Setup

Usage:
  bash flash-magisk-termux-setup.sh [--setup | --status | --verify-root]

  --setup        Install Termux prerequisites, download the official Magisk APK,
                 verify its published SHA-256 when provided, and open Android's
                 package installer. This is the default.
  --status       Read-only device, Magisk app, and su availability report.
  --verify-root  Request su authorization and require UID 0.
  --help         Show this help.

This script cannot root itself, unlock a bootloader, or authorize Magisk.
Initial installation requires a supported/unlocked bootloader, exact stock
firmware for this device/build, Magisk image patching, and a device-specific
flash procedure. Bootloader unlocking commonly wipes user data.

No fastboot flash, dd, raw block-device writes, or boot partition changes
are performed by this script.
EOF
}

require_termux() {
    if [[ -z "${PREFIX:-}" || ! -x "${PREFIX:-}/bin/pkg" ]]; then
        err 'Run this script inside Termux.'
        return 1
    fi
}

install_packages() {
    info 'Updating Termux repositories...'
    pkg update -y || { err 'Termux package index update failed.'; return 1; }
    info 'Installing curl, Python, Termux tools, and OpenSSL...'
    pkg install -y curl python termux-tools openssl-tool || {
        err 'Could not install Termux prerequisites.'
        return 1
    }
    command -v curl >/dev/null
    command -v python >/dev/null
    command -v termux-open >/dev/null
    ok 'Termux prerequisites are ready.'
}

download_magisk() {
    local metadata name url digest tag tmp apk size actual
    mkdir -p "$CACHE"
    chmod 700 "$CACHE"
    info 'Reading the latest release from topjohnwu/Magisk...'
    curl --fail --silent --show-error --location --retry 3 --connect-timeout 15 \
        --proto '=https' --tlsv1.2 \
        -H 'Accept: application/vnd.github+json' \
        -H 'User-Agent: FLASH-Magisk-Termux-Setup' \
        -o "$CACHE/release.json" "$API"

    metadata="$(python - "$CACHE/release.json" <<'PY'
import json, re, sys
from urllib.parse import urlparse
with open(sys.argv[1], encoding="utf-8") as f:
    release = json.load(f)
for asset in release.get("assets", []):
    name = str(asset.get("name") or "")
    url = str(asset.get("browser_download_url") or "")
    parsed = urlparse(url)
    if not re.fullmatch(r"Magisk-v[0-9][A-Za-z0-9._+-]*\.apk", name):
        continue
    if parsed.scheme != "https" or parsed.netloc.lower() != "github.com":
        continue
    if not parsed.path.startswith("/topjohnwu/Magisk/releases/download/"):
        continue
    digest = str(asset.get("digest") or "")
    if digest and not re.fullmatch(r"sha256:[0-9a-fA-F]{64}", digest):
        raise SystemExit("Unsupported GitHub digest format")
    print(name)
    print(url)
    print(digest)
    print(release.get("tag_name", "unknown"))
    break
else:
    raise SystemExit("No official Magisk APK found in the latest release")
PY
)" || { err 'Could not identify a valid official Magisk APK.'; return 1; }

    mapfile -t fields <<< "$metadata"
    name="${fields[0]:-}"
    url="${fields[1]:-}"
    digest="${fields[2]:-}"
    tag="${fields[3]:-unknown}"
    [[ -n "$name" && -n "$url" ]] || { err 'Release metadata is incomplete.'; return 1; }

    tmp="$CACHE/.download.$$"
    apk="$CACHE/$name"
    info "Downloading $name ($tag)..."
    rm -f -- "$tmp"
    curl --fail --silent --show-error --location --retry 3 --connect-timeout 15 \
        --proto '=https' --tlsv1.2 \
        -H 'User-Agent: FLASH-Magisk-Termux-Setup' \
        -o "$tmp" "$url"

    size="$(wc -c < "$tmp" | tr -d '[:space:]')"
    if [[ ! "$size" =~ ^[0-9]+$ ]] || (( size < 500000 )); then
        rm -f -- "$tmp"
        err 'Downloaded file is unexpectedly small; refusing to open it.'
        return 1
    fi

    if [[ -n "$digest" ]]; then
        actual="$(openssl dgst -sha256 "$tmp" | awk '{print $NF}')"
        [[ "${actual,,}" == "${digest#sha256:}" ]] || {
            rm -f -- "$tmp"
            err 'SHA-256 mismatch; refusing to install this APK.'
            return 1
        }
        ok 'GitHub-published SHA-256 verified.'
    else
        warn 'GitHub provided no SHA-256 digest; the download was restricted to its official HTTPS release URL.'
    fi

    chmod 600 "$tmp"
    mv -f -- "$tmp" "$apk"
    ok "Saved: $apk"
    info 'Opening Android package installer. Confirm installation on the phone.'
    termux-open --content-type application/vnd.android.package-archive "$apk" || \
        warn "Open this APK manually: $apk"

    cat <<'EOF'

NEXT STEPS — DEVICE-SPECIFIC, NOT AUTOMATED
1. Install the APK and open Magisk.
2. Check the manufacturer's bootloader-unlock procedure and back up your data.
3. Obtain stock firmware matching the exact installed device/build.
4. Patch the correct image in Magisk (boot/init_boot/vendor_boot/recovery,
   depending on the device and Android release).
5. Follow the manufacturer's/device-specific instructions to transfer and flash
   that patched image. Never use an image patched for another device/build.
6. Reboot, complete Magisk setup, then run this script with --verify-root.
EOF
}

show_status() {
    printf '%s v%s\n' "$APP_NAME" "$VERSION"
    printf 'Manufacturer : %s\n' "$(getprop ro.product.manufacturer 2>/dev/null || echo unknown)"
    printf 'Model        : %s\n' "$(getprop ro.product.model 2>/dev/null || echo unknown)"
    printf 'Android API  : %s\n' "$(getprop ro.build.version.sdk 2>/dev/null || echo unknown)"
    if command -v su >/dev/null 2>&1; then
        printf 'su command   : available (not yet verified)\n'
    else
        printf 'su command   : not found\n'
    fi
    if pm path com.topjohnwu.magisk >/dev/null 2>&1; then
        printf 'Magisk app   : installed\n'
    else
        printf 'Magisk app   : not detected\n'
    fi
    printf 'Root state   : not tested; use --verify-root to request authorization\n'
}

verify_root() {
    local uid version
    command -v su >/dev/null 2>&1 || { err 'su not found; Magisk root is unavailable.'; return 1; }
    info 'Requesting root through su. Approve Termux in Magisk if prompted...'
    uid="$(su -c 'id -u' 2>/dev/null | tr -d '\r' | tail -n 1 || true)"
    [[ "$uid" == 0 ]] || {
        err 'UID 0 was not returned. Check Magisk installation and Termux under Magisk > Superuser.'
        return 1
    }
    ok 'Root verified: su returned UID 0.'
    version="$(su -c 'magisk -v' 2>/dev/null | tr -d '\r' | tail -n 1 || true)"
    [[ -z "$version" ]] || printf 'Magisk version: %s\n' "$version"
}

main() {
    local mode='setup'
    while (($#)); do
        case "$1" in
            --setup) mode='setup' ;;
            --status) mode='status' ;;
            --verify-root) mode='verify' ;;
            --help|-h) usage; return 0 ;;
            *) err "Unknown option: $1"; usage; return 2 ;;
        esac
        shift
    done
    require_termux || return 1
    case "$mode" in
        setup) install_packages && download_magisk ;;
        status) show_status ;;
        verify) verify_root ;;
    esac
}
main "$@"
