#!/usr/bin/env bash
# FLASH - Fully automated Discord Phoenix + Sunbird installer for Kali Linux.
# Installs the Sunbird-supported Phoenix build, then creates a Desktop shortcut.
# Supported architectures: x86-64 and ARM64.

set -Eeuo pipefail

readonly OFFICIAL_INSTALLER_URL="https://assets.sunbird.tools/plugins/install-discord.sh"

log() {
    printf '\n[FLASH • KALI] %s\n' "$*"
}

fail() {
    printf '\n[ERROR] %s\n' "$*" >&2
    exit 1
}

# Install per-user. Only APT dependency installation uses sudo.
if [[ "${EUID}" -eq 0 ]]; then
    fail "Run this script as your normal desktop user, not with sudo. It requests sudo only to install system dependencies."
fi

[[ -n "${HOME:-}" && -d "$HOME" ]] || fail 'HOME is unset or does not point to a directory.'
readonly DATA_HOME="${XDG_DATA_HOME:-${HOME}/.local/share}"
readonly APPLICATIONS_DIR="${DATA_HOME}/applications"
SUNBIRD_MENU_ENTRY="${APPLICATIONS_DIR}/sunbird.desktop"
readonly SUNBIRD_LAUNCHER="${DATA_HOME}/sunbird/sunbird"
[[ -r /etc/os-release ]] || fail 'Cannot identify this operating system (/etc/os-release is missing).'
# shellcheck disable=SC1091
source /etc/os-release
if [[ "${ID:-}" != "kali" && " ${ID_LIKE:-} " != *" debian "* && "${ID:-}" != "debian" && "${ID:-}" != "ubuntu" ]]; then
    fail "This installer is intended for Kali Linux and Debian-family systems. Detected: ${PRETTY_NAME:-unknown}."
fi

case "$(uname -m)" in
    x86_64|amd64)
        log 'Detected supported architecture: x86-64.'
        ;;
    aarch64|arm64)
        log 'Detected supported architecture: ARM64.'
        ;;
    *)
        fail "Unsupported architecture: $(uname -m). Sunbird documents Linux support for x86-64 and ARM64."
        ;;
esac

command -v apt-get >/dev/null 2>&1 || fail 'APT is required but apt-get was not found.'

# The official installer needs curl, tar, and brotli (or Node). setsid lets it
# detect that it has no controlling terminal, in which case upstream selects
# the first/recommended Phoenix build and leaves Sunbird enabled by default.
missing=()
command -v curl >/dev/null 2>&1 || missing+=(curl)
command -v brotli >/dev/null 2>&1 || missing+=(brotli)
command -v tar >/dev/null 2>&1 || missing+=(tar)
command -v python3 >/dev/null 2>&1 || missing+=(python3)
command -v setsid >/dev/null 2>&1 || missing+=(util-linux)
command -v xdg-user-dir >/dev/null 2>&1 || missing+=(xdg-user-dirs)
if ! dpkg-query -W -f='${Status}' ca-certificates 2>/dev/null | grep -q 'install ok installed'; then
    missing+=(ca-certificates)
fi

if (("${#missing[@]}")); then
    # Remove duplicate package names before apt-get.
    mapfile -t missing < <(printf '%s\n' "${missing[@]}" | sort -u)
    log "Installing required packages: ${missing[*]}"
    command -v sudo >/dev/null 2>&1 || fail "Missing packages (${missing[*]}), and sudo is not installed. Install sudo or install these APT packages manually."
    sudo -v
    sudo apt-get update
    sudo apt-get install -y --no-install-recommends "${missing[@]}"
else
    log 'All required system dependencies are already installed.'
fi

# Download the official installer to a temporary file before executing it.
tmp_dir="$(mktemp -d)"
cleanup() {
    rm -rf -- "$tmp_dir"
}
trap cleanup EXIT

installer="${tmp_dir}/install-discord.sh"
log "Downloading the official Sunbird installer from ${OFFICIAL_INSTALLER_URL}..."
curl --proto '=https' --tlsv1.2 --fail --silent --show-error --location \
    "$OFFICIAL_INSTALLER_URL" \
    --output "$installer"
[[ -s "$installer" ]] || fail 'The official installer download is empty.'
sh -n "$installer" || fail 'The downloaded official installer failed its shell syntax check.'

# No controlling TTY means upstream automatically selects its first (recommended,
# Sunbird-supported) Discord Phoenix build and installs Sunbird for that build.
# The official installer verifies the Discord package SHA-256 before extraction.
repair_sunbird_loader() {
    local site="${SUNBIRD_SITE:-https://assets.sunbird.tools}"
    local channel="${SUNBIRD_CHANNEL:-stable}"
    local base="$site"
    local platform filename manifest discord_build metadata remote_path loader_version expected_crc
    local loader_url loader_tmp actual_crc sunbird_home

    case "$site" in
        https://*) site="${site%/}" ;;
        *) printf '[ERROR] Refusing non-HTTPS Sunbird site: %s\n' "$site" >&2; return 1 ;;
    esac
    case "$channel" in
        stable) base="$site" ;;
        prerelease) base="$site/prerelease" ;;
        *) printf '[ERROR] Unsupported Sunbird channel: %s\n' "$channel" >&2; return 1 ;;
    esac

    case "$(uname -m)" in
        x86_64|amd64) platform=linux-x86_64 ;;
        aarch64|arm64) platform=linux-aarch64 ;;
        *) printf '[ERROR] Unsupported loader architecture: %s\n' "$(uname -m)" >&2; return 1 ;;
    esac
    filename="libphoenix-${platform}.so"
    sunbird_home="${XDG_DATA_HOME:-$HOME/.local/share}/sunbird"

    # The official installer writes the selected Phoenix version marker here.
    discord_build="$(cat "$HOME/.local/opt/discord-phoenix/.install-discord" 2>/dev/null || true)"
    if [[ ! "$discord_build" =~ ^[0-9]+([.][0-9]+)+$ ]]; then
        printf '[ERROR] Cannot read a valid Phoenix build marker from %s\n' \
            "$HOME/.local/opt/discord-phoenix/.install-discord" >&2
        return 1
    fi

    manifest="${tmp_dir}/sunbird-version.json"
    printf '[FLASH] Fetching Sunbird update metadata with retries...\n'
    if ! curl --proto '=https' --tlsv1.2 --fail --silent --show-error --location \
        --retry 5 --retry-all-errors --retry-delay 3 --connect-timeout 30 --max-time 180 \
        "$base/version.json" --output "$manifest"; then
        printf '[ERROR] Could not download %s/version.json\n' "$base" >&2
        return 1
    fi

    # Current manifests put current CRCs in loader_crcs, while older Discord
    # builds can require a historical loader from discord_loaders.
    metadata="$(python3 - "$manifest" "$discord_build" "$platform" <<'PY'
import json
import sys

manifest_path, discord_build, platform = sys.argv[1:]
filename = f"libphoenix-{platform}.so"
with open(manifest_path, "r", encoding="utf-8") as source:
    data = json.load(source)

mapped = data.get("discord_loaders", {}).get(discord_build)
mapped_crc = mapped.get("crcs", {}).get(platform) if mapped is not None else None
if mapped_crc is not None:
    version = mapped.get("version")
    release = mapped.get("release")
    if not release or not version:
        raise SystemExit(f"Incomplete historical loader metadata for Discord {discord_build}")
    crc = mapped_crc
    remote_path = f"loaders/{release}/{filename}"
else:
    version = data.get("loader")
    crc = data.get("loader_crcs", {}).get(filename)
    if not version or crc is None:
        raise SystemExit(f"No current loader metadata for {platform}")
    remote_path = f"plugins/{filename}"

print(f"{remote_path}\t{version}\t{int(crc)}")
PY
    )" || return 1

    IFS=

# Sunbird officially creates this application-menu entry. Copy it to the
# user's configured Desktop directory to provide a direct desktop shortcut.
if [[ ! -f "$SUNBIRD_MENU_ENTRY" ]]; then
    # Fallback in case an upstream release changes its app-menu filename.
    candidate=''
    while IFS= read -r -d '' file; do
        if grep -qx 'Name=Sunbird' "$file" && grep -q '^Exec=' "$file"; then
            candidate="$file"
            break
        fi
    done < <(find "$APPLICATIONS_DIR" -maxdepth 1 -type f -name '*.desktop' -print0 2>/dev/null)
    [[ -n "$candidate" ]] && SUNBIRD_MENU_ENTRY="$candidate"
fi

if [[ ! -f "$SUNBIRD_MENU_ENTRY" ]]; then
    [[ -x "$SUNBIRD_LAUNCHER" ]] || fail "Sunbird's launcher was not found at $SUNBIRD_LAUNCHER and no application-menu entry was created."
    mkdir -p "$APPLICATIONS_DIR"
    cat > "$SUNBIRD_MENU_ENTRY" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Sunbird
Comment=Discord Phoenix with Sunbird plugins
Exec="$SUNBIRD_LAUNCHER" %U
Icon=tools.sunbird.Sunbird
Terminal=false
Categories=Network;InstantMessaging;
MimeType=x-scheme-handler/discord;
DESKTOP
fi

# xdg-user-dir handles localized Desktop folder names and XDG configuration.
desktop_dir="$(xdg-user-dir DESKTOP 2>/dev/null || true)"
[[ -n "$desktop_dir" ]] || desktop_dir="$HOME/Desktop"
mkdir -p "$desktop_dir"
desktop_shortcut="${desktop_dir%/}/Sunbird.desktop"
cp -- "$SUNBIRD_MENU_ENTRY" "$desktop_shortcut"
chmod 0755 "$desktop_shortcut"

# Mark the .desktop file trusted where the desktop environment supports it.
if command -v gio >/dev/null 2>&1; then
    gio set "$desktop_shortcut" metadata::trusted true >/dev/null 2>&1 || true
fi
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APPLICATIONS_DIR" >/dev/null 2>&1 || true
fi

[[ -x "$SUNBIRD_LAUNCHER" ]] || fail 'Installation returned successfully, but the Sunbird launcher is missing.'
[[ -f "$desktop_shortcut" ]] || fail 'Sunbird installed, but the Desktop shortcut could not be created.'

log 'Installation completed successfully.'
printf 'Phoenix directory: %s\n' "$HOME/.local/opt/discord-phoenix"
printf 'Sunbird launcher:  %s\n' "$SUNBIRD_LAUNCHER"
printf 'Desktop shortcut:  %s\n' "$desktop_shortcut"
printf '\nOpen Sunbird from the desktop shortcut or the application menu.\n'
\t' read -r remote_path loader_version expected_crc <<<"$metadata"
    [[ "$remote_path" =~ ^(plugins|loaders/v[0-9]+[.][0-9]+[.][0-9]+)/libphoenix-linux-(x86_64|aarch64)[.]so$ ]] || {
        printf '[ERROR] Sunbird returned an unexpected loader path: %s\n' "$remote_path" >&2
        return 1
    }
    [[ "$loader_version" =~ ^[A-Za-z0-9.-]+$ && "$expected_crc" =~ ^[0-9]+$ ]] || {
        printf '[ERROR] Sunbird returned invalid loader version or CRC metadata.\n' >&2
        return 1
    }

    if [[ "$remote_path" == loaders/* ]]; then
        loader_url="$site/$remote_path"
    else
        loader_url="$base/$remote_path"
    fi
    loader_tmp="${tmp_dir}/${filename}"

    loader_crc32() {
        python3 - "$1" <<'PY'
import sys
import zlib

crc = 0
with open(sys.argv[1], "rb") as source:
    for chunk in iter(lambda: source.read(1024 * 1024), b""):
        crc = zlib.crc32(chunk, crc)
print(crc & 0xffffffff)
PY
    }

    # A previous failed run may already have left a fully verified loader.
    if [[ -f "$sunbird_home/libphoenix.so" && -f "$sunbird_home/version" ]] &&
        [[ "$(cat "$sunbird_home/version")" == "$loader_version" ]]; then
        actual_crc="$(loader_crc32 "$sunbird_home/libphoenix.so")"
        if [[ "$actual_crc" == "$expected_crc" ]]; then
            printf '[FLASH] Existing Sunbird loader is already valid: %s (CRC32 %s)\n' \
                "$loader_version" "$actual_crc"
            return 0
        fi
        printf '[FLASH] Existing Sunbird loader failed CRC validation; replacing it.\n'
    fi

    printf '[FLASH] Downloading Sunbird loader %s (extended timeout and retries)...\n' "$loader_version"
    if ! curl --proto '=https' --tlsv1.2 --fail --show-error --location --progress-bar \
        --retry 5 --retry-all-errors --retry-delay 3 --connect-timeout 30 --max-time 600 \
        "$loader_url" --output "$loader_tmp"; then
        printf '[ERROR] Loader download failed: %s\n' "$loader_url" >&2
        return 1
    fi

    actual_crc="$(loader_crc32 "$loader_tmp")" || return 1
    if [[ "$actual_crc" != "$expected_crc" ]]; then
        printf '[ERROR] Sunbird loader CRC mismatch. Expected %s, received %s. The file was not installed.\n' \
            "$expected_crc" "$actual_crc" >&2
        return 1
    fi

    mkdir -p "$sunbird_home"
    install -m 0644 "$loader_tmp" "$sunbird_home/libphoenix.so.new"
    printf '%s\n' "$loader_version" > "$sunbird_home/version.new"
    mv -f "$sunbird_home/libphoenix.so.new" "$sunbird_home/libphoenix.so"
    mv -f "$sunbird_home/version.new" "$sunbird_home/version"

    printf '[FLASH] Verified Sunbird loader installed: %s (CRC32 %s)\n' \
        "$loader_version" "$actual_crc"
    return 0
}

if [[ -x "$SUNBIRD_LAUNCHER" && -s "$HOME/.local/opt/discord-phoenix/.install-discord" ]] &&
    [[ -x "$HOME/.local/opt/discord-phoenix/bin/discord-phoenix" || -x "$HOME/.local/opt/discord-phoenix/bin/DiscordDevelopment" ]]; then
    log 'Existing Phoenix and Sunbird installation detected. Verifying its loader without downloading Phoenix again.'
    repair_sunbird_loader || fail 'The existing Phoenix installation was found, but Sunbird loader recovery failed. The error above identifies the failed download or verification step.'
else
    log 'Installing the recommended Discord Phoenix build and Sunbird automatically...'
    log 'No build menu is shown: the official installer defaults to its recommended build.'
    if ! setsid -w sh "$installer" </dev/null; then
        log 'The upstream installer could not finish its first loader update. Attempting a verified loader recovery.'
        [[ -x "$SUNBIRD_LAUNCHER" ]] || fail 'The official Phoenix/Sunbird installer failed before creating the Sunbird launcher. Review the preceding error.'
        repair_sunbird_loader || fail 'Phoenix and the Sunbird launcher were installed, but the verified loader recovery also failed. The error above identifies the failed download or verification step.'
        log 'Sunbird loader recovered and installed successfully.'
    fi
fi

# Sunbird officially creates this application-menu entry. Copy it to the
# user's configured Desktop directory to provide a direct desktop shortcut.
if [[ ! -f "$SUNBIRD_MENU_ENTRY" ]]; then
    # Fallback in case an upstream release changes its app-menu filename.
    candidate=''
    while IFS= read -r -d '' file; do
        if grep -qx 'Name=Sunbird' "$file" && grep -q '^Exec=' "$file"; then
            candidate="$file"
            break
        fi
    done < <(find "$APPLICATIONS_DIR" -maxdepth 1 -type f -name '*.desktop' -print0 2>/dev/null)
    [[ -n "$candidate" ]] && SUNBIRD_MENU_ENTRY="$candidate"
fi

if [[ ! -f "$SUNBIRD_MENU_ENTRY" ]]; then
    [[ -x "$SUNBIRD_LAUNCHER" ]] || fail "Sunbird's launcher was not found at $SUNBIRD_LAUNCHER and no application-menu entry was created."
    mkdir -p "$APPLICATIONS_DIR"
    cat > "$SUNBIRD_MENU_ENTRY" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Sunbird
Comment=Discord Phoenix with Sunbird plugins
Exec="$SUNBIRD_LAUNCHER" %U
Icon=tools.sunbird.Sunbird
Terminal=false
Categories=Network;InstantMessaging;
MimeType=x-scheme-handler/discord;
DESKTOP
fi

# xdg-user-dir handles localized Desktop folder names and XDG configuration.
desktop_dir="$(xdg-user-dir DESKTOP 2>/dev/null || true)"
[[ -n "$desktop_dir" ]] || desktop_dir="$HOME/Desktop"
mkdir -p "$desktop_dir"
desktop_shortcut="${desktop_dir%/}/Sunbird.desktop"
cp -- "$SUNBIRD_MENU_ENTRY" "$desktop_shortcut"
chmod 0755 "$desktop_shortcut"

# Mark the .desktop file trusted where the desktop environment supports it.
if command -v gio >/dev/null 2>&1; then
    gio set "$desktop_shortcut" metadata::trusted true >/dev/null 2>&1 || true
fi
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APPLICATIONS_DIR" >/dev/null 2>&1 || true
fi

[[ -x "$SUNBIRD_LAUNCHER" ]] || fail 'Installation returned successfully, but the Sunbird launcher is missing.'
[[ -f "$desktop_shortcut" ]] || fail 'Sunbird installed, but the Desktop shortcut could not be created.'

log 'Installation completed successfully.'
printf 'Phoenix directory: %s\n' "$HOME/.local/opt/discord-phoenix"
printf 'Sunbird launcher:  %s\n' "$SUNBIRD_LAUNCHER"
printf 'Desktop shortcut:  %s\n' "$desktop_shortcut"
printf '\nOpen Sunbird from the desktop shortcut or the application menu.\n'
