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
log 'Installing the recommended Discord Phoenix build and Sunbird automatically...'
log 'No build menu is shown: the official installer defaults to its recommended build.'
if ! setsid -w sh "$installer" </dev/null; then
    fail 'The official Phoenix + Sunbird installation failed. Review the messages above and retry after checking your network connection.'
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
