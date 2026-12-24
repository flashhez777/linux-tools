#!/usr/bin/env bash
# FLASH_KALI_PRIVACY_TUNER_INSTALLER_V5
set -Eeuo pipefail

ENGINE_ID='FLASH_KALI_PRIVACY_TUNER_V1'
RAW_BASE='https://raw.githubusercontent.com/flashhez777/linux-tools/feature/kali-privacy-tuner'
ARCHIVE_SHA256='8f40d8558ea4bfd6787a3d561c85996a06c7d69021d10d2e0e4ed66a9fdec541'
APP_DIR='/usr/local/lib/flash-kali-privacy-tuner'
ENGINE_PATH="$APP_DIR/flash_kali_privacy_tuner.py"
COMMAND_PATH='/usr/local/sbin/flash-kali-privacy-tuner'
STATE_PATH='/var/lib/flash-kali-privacy-tuner/state.json'
AUTO_APPLY=1
ACTION='install'
PROFILE='strict'
AUTO_REMOVE_REPORTERS=1
ENABLE_RESIST_FINGERPRINTING=1
INSTALL_UBLOCK=1
APPLY_FLAGS=()

log() { printf '[FLASH][PRIVACY] %s\n' "$*"; }
fail() { printf '[FLASH][PRIVACY][ERROR] %s\n' "$*" >&2; exit 1; }

usage() {
    cat <<'EOF'
Usage:
  curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/feature/kali-privacy-tuner/install-flash-kali-privacy-tuner.sh | sudo bash
  sudo bash install-flash-kali-privacy-tuner.sh [options]

Options:
  --install-only              Install without applying the profile
  --profile strict|balanced   Select Firefox tracking protection (default: strict)
  --resist-fingerprinting     Enable stronger Firefox fingerprint resistance
  --install-ublock            Force-install uBlock Origin using Firefox policy
  --randomize-wifi-mac        Opt in to NetworkManager Wi-Fi MAC randomization
  --keep-reporters            Do not remove allowlisted telemetry reporter packages
  --no-resist-fingerprinting  Keep Firefox's stronger anti-fingerprinting mode off
  --no-ublock                 Do not force-install uBlock Origin in Firefox
  --uninstall                 Restore settings and package state, then uninstall
EOF
}

while (($#)); do
    case "$1" in
        --install-only|--no-apply) AUTO_APPLY=0; shift ;;
        --uninstall) ACTION='uninstall'; shift ;;
        --profile)
            (($# >= 2)) || fail '--profile requires strict or balanced.'
            PROFILE="$2"; shift 2 ;;
        --resist-fingerprinting) APPLY_FLAGS+=(--resist-fingerprinting); shift ;;
        --install-ublock) INSTALL_UBLOCK=1; shift ;;
        --keep-reporters) AUTO_REMOVE_REPORTERS=0; shift ;;
        --no-resist-fingerprinting) ENABLE_RESIST_FINGERPRINTING=0; shift ;;
        --no-ublock) INSTALL_UBLOCK=0; shift ;;
        --randomize-wifi-mac) APPLY_FLAGS+=(--randomize-wifi-mac); shift ;;
        -h|--help) usage; exit 0 ;;
        *) fail "Unknown argument: $1" ;;
    esac
done
[[ "$PROFILE" == strict || "$PROFILE" == balanced ]] || fail 'Profile must be strict or balanced.'
[[ "$EUID" -eq 0 ]] || fail 'Run through sudo, for example: curl ... | sudo bash.'
[[ -r /etc/os-release ]] || fail '/etc/os-release is missing.'
# shellcheck disable=SC1091
. /etc/os-release
ids=" ${ID:-} ${ID_LIKE:-} "
[[ "$ids" == *' kali '* || "$ids" == *' debian '* ]] ||
    fail "Kali/Debian-family systems only (detected: ${PRETTY_NAME:-unknown})."

ensure_dependencies() {
    local missing=() command_name package_name
    for command_name in curl tar xz python3 sha256sum; do
        if ! command -v "$command_name" >/dev/null 2>&1; then
            case "$command_name" in
                curl) package_name=curl ;;
                tar) package_name=tar ;;
                xz) package_name=xz-utils ;;
                python3) package_name=python3 ;;
                sha256sum) package_name=coreutils ;;
            esac
            missing+=("$package_name")
        fi
    done
    if [[ ! -s /etc/ssl/certs/ca-certificates.crt ]]; then
        missing+=(ca-certificates)
    fi
    if [[ -f /usr/share/glib-2.0/schemas/org.gnome.desktop.privacy.gschema.xml ]] &&
       ! command -v dconf >/dev/null 2>&1; then
        missing+=(dconf-cli)
    fi
    if ((${#missing[@]})); then
        command -v apt-get >/dev/null 2>&1 || fail 'Missing dependencies and apt-get is unavailable.'
        log "Installing required dependencies: ${missing[*]}"
        export DEBIAN_FRONTEND=noninteractive
        apt-get update
        apt-get install -y --no-install-recommends "${missing[@]}"
    fi
    for command_name in curl tar xz python3 sha256sum; do
        command -v "$command_name" >/dev/null 2>&1 || fail "Required dependency remains unavailable: $command_name"
    done
    if [[ -f /usr/share/glib-2.0/schemas/org.gnome.desktop.privacy.gschema.xml ]]; then
        command -v dconf >/dev/null 2>&1 || fail 'GNOME privacy schema is present, but dconf is unavailable after dependency setup.'
    fi
}

if [[ "$ACTION" == uninstall ]]; then
    [[ ! -L "$APP_DIR" && ! -L "$ENGINE_PATH" && ! -L "$COMMAND_PATH" ]] ||
        fail 'Refusing to uninstall through a symbolic-link path.'
    if [[ -x "$COMMAND_PATH" ]] && grep -Fq 'FLASH_KALI_PRIVACY_TUNER_LAUNCHER_V1' "$COMMAND_PATH"; then
        "$COMMAND_PATH" restore || fail 'Restore failed; installed files were retained.'
    fi
    [[ ! -e "$STATE_PATH" ]] || fail "Recovery state remains at $STATE_PATH; resolve conflicts before uninstalling."
    if [[ -f "$ENGINE_PATH" ]] && grep -Fq "INSTALL_ID = \"$ENGINE_ID\"" "$ENGINE_PATH"; then rm -f -- "$ENGINE_PATH"; fi
    if [[ -f "$COMMAND_PATH" ]] && grep -Fq 'FLASH_KALI_PRIVACY_TUNER_LAUNCHER_V1' "$COMMAND_PATH"; then rm -f -- "$COMMAND_PATH"; fi
    rmdir "$APP_DIR" 2>/dev/null || true
    log 'Uninstalled; non-FLASH files were preserved.'
    exit 0
fi

ensure_dependencies
TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/flash-privacy.XXXXXX")"
trap 'rm -rf -- "$TMP_DIR"' EXIT
BUNDLE="$TMP_DIR/flash-kali-privacy-tuner.tar.xz"
log 'Downloading the SHA-256-pinned repository source bundle over HTTPS.'
curl --fail --silent --show-error --location --retry 4 --retry-all-errors \
    --connect-timeout 10 --max-time 180 --proto '=https' --tlsv1.2 \
    "$RAW_BASE/assets/flash-kali-privacy-tuner.tar.xz" -o "$BUNDLE"
echo "$ARCHIVE_SHA256  $BUNDLE" | sha256sum --check --status ||
    fail 'Privacy-tuner archive SHA-256 verification failed; nothing was installed.'
install -d -m 0700 "$TMP_DIR/payload"
tar -xJf "$BUNDLE" -C "$TMP_DIR/payload" flash_kali_privacy_tuner.py ||
    fail 'Engine archive extraction failed.'
SOURCE="$TMP_DIR/payload/flash_kali_privacy_tuner.py"
grep -Fq "INSTALL_ID = \"$ENGINE_ID\"" "$SOURCE" || fail 'Downloaded engine identity check failed.'
python3 -m py_compile "$SOURCE" || fail 'Python syntax validation failed.'
python3 "$SOURCE" --help >/dev/null || fail 'CLI self-check failed.'

[[ ! -L "$APP_DIR" && ! -L "$ENGINE_PATH" && ! -L "$COMMAND_PATH" ]] ||
    fail 'Refusing to install through a symbolic-link path.'
[[ ! -e "$ENGINE_PATH" ]] || grep -Fq "INSTALL_ID = \"$ENGINE_ID\"" "$ENGINE_PATH" ||
    fail 'Refusing to overwrite a non-FLASH engine.'
[[ ! -e "$COMMAND_PATH" ]] || grep -Fq 'FLASH_KALI_PRIVACY_TUNER_LAUNCHER_V1' "$COMMAND_PATH" ||
    fail 'Refusing to overwrite a non-FLASH command.'
install -d -m 0755 "$APP_DIR" /usr/local/sbin
install -m 0755 "$SOURCE" "$ENGINE_PATH.new"
mv -f -- "$ENGINE_PATH.new" "$ENGINE_PATH"
cat > "$TMP_DIR/launcher" <<'LAUNCHER'
#!/usr/bin/env bash
# FLASH_KALI_PRIVACY_TUNER_LAUNCHER_V1
exec /usr/bin/env python3 /usr/local/lib/flash-kali-privacy-tuner/flash_kali_privacy_tuner.py "$@"
LAUNCHER
install -m 0755 "$TMP_DIR/launcher" "$COMMAND_PATH.new"
mv -f -- "$COMMAND_PATH.new" "$COMMAND_PATH"
log 'Installed flash-kali-privacy-tuner.'

if (( AUTO_APPLY )); then
    if (( AUTO_REMOVE_REPORTERS )); then APPLY_FLAGS+=(--remove-reporters); fi
    if (( ENABLE_RESIST_FINGERPRINTING )); then APPLY_FLAGS+=(--resist-fingerprinting); fi
    if (( INSTALL_UBLOCK )); then APPLY_FLAGS+=(--install-ublock); fi
    log "Applying and configuring the $PROFILE system privacy profile as root."
    "$COMMAND_PATH" apply --profile "$PROFILE" "${APPLY_FLAGS[@]}"
    log 'Configuration verification: reading back effective managed settings.'
    "$COMMAND_PATH" status
    log 'Automatic download, install, configuration, and status verification completed.'
else
    log 'Install-only selected; no privacy settings were changed.'
    "$COMMAND_PATH" status
fi
