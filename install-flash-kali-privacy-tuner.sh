#!/usr/bin/env bash
# FLASH_KALI_PRIVACY_TUNER_INSTALLER_V1
set -Eeuo pipefail

ENGINE_ID='FLASH_KALI_PRIVACY_TUNER_V1'
RAW_BASE="${FLASH_RAW_BASE:-https://raw.githubusercontent.com/flashhez777/linux-tools/main}"
APP_DIR='/usr/local/lib/flash-kali-privacy-tuner'
ENGINE_PATH="$APP_DIR/flash_kali_privacy_tuner.py"
COMMAND_PATH='/usr/local/sbin/flash-kali-privacy-tuner'
STATE_PATH='/var/lib/flash-kali-privacy-tuner/state.json'
AUTO_APPLY=1
ACTION='install'
fail() { printf '[FLASH][PRIVACY][ERROR] %s\n' "$*" >&2; exit 1; }

for arg in "$@"; do
    case "$arg" in
        --install-only|--no-apply) AUTO_APPLY=0 ;;
        --uninstall) ACTION='uninstall' ;;
        -h|--help) echo 'Usage: sudo bash install-flash-kali-privacy-tuner.sh [--install-only|--uninstall]'; exit 0 ;;
        *) fail "Unknown argument: $arg" ;;
    esac
done
[[ "$RAW_BASE" == https://raw.githubusercontent.com/flashhez777/linux-tools/* ]] ||
    fail 'Only the official raw.githubusercontent.com/flashhez777/linux-tools path is accepted.'
[[ "$EUID" -eq 0 ]] || fail 'Run as root: sudo bash install-flash-kali-privacy-tuner.sh'
command -v python3 >/dev/null 2>&1 || fail 'Python 3 is required.'
[[ -r /etc/os-release ]] || fail '/etc/os-release is missing.'
# shellcheck disable=SC1091
. /etc/os-release
ids=" ${ID:-} ${ID_LIKE:-} "
[[ "$ids" == *' kali '* || "$ids" == *' debian '* ]] || fail 'Kali/Debian-family systems only.'

if [[ "$ACTION" == uninstall ]]; then
    if [[ -x "$COMMAND_PATH" ]] && grep -Fq 'FLASH_KALI_PRIVACY_TUNER_LAUNCHER_V1' "$COMMAND_PATH"; then
        "$COMMAND_PATH" restore || fail 'Restore failed; installed files were retained.'
    fi
    [[ ! -e "$STATE_PATH" ]] || fail "Recovery state remains at $STATE_PATH; resolve conflicts before uninstalling."
    if [[ -f "$ENGINE_PATH" ]] && grep -Fq "INSTALL_ID = \"$ENGINE_ID\"" "$ENGINE_PATH"; then rm -f -- "$ENGINE_PATH"; fi
    if [[ -f "$COMMAND_PATH" ]] && grep -Fq 'FLASH_KALI_PRIVACY_TUNER_LAUNCHER_V1' "$COMMAND_PATH"; then rm -f -- "$COMMAND_PATH"; fi
    rmdir "$APP_DIR" 2>/dev/null || true
    echo '[FLASH][PRIVACY] Uninstalled; non-FLASH files were preserved.'
    exit 0
fi

TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/flash-privacy.XXXXXX")"
trap 'rm -rf -- "$TMP_DIR"' EXIT
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
LOCAL_ARCHIVE="$SCRIPT_DIR/assets/flash-kali-privacy-tuner.tar.xz"
if [[ -f "$LOCAL_ARCHIVE" ]]; then
    install -m 0600 "$LOCAL_ARCHIVE" "$TMP_DIR/bundle.tar.xz"
else
    command -v curl >/dev/null 2>&1 || fail 'curl is required.'
    command -v tar >/dev/null 2>&1 || fail 'tar is required.'
    curl --fail --silent --show-error --location --retry 3 --connect-timeout 10 --max-time 120 \
        --proto '=https' --tlsv1.2 "$RAW_BASE/assets/flash-kali-privacy-tuner.tar.xz" -o "$TMP_DIR/bundle.tar.xz"
fi
install -d -m 0700 "$TMP_DIR/payload"
tar -xJf "$TMP_DIR/bundle.tar.xz" -C "$TMP_DIR/payload" flash_kali_privacy_tuner.py || fail 'Engine archive extraction failed.'
SOURCE="$TMP_DIR/payload/flash_kali_privacy_tuner.py"
grep -Fq "INSTALL_ID = \"$ENGINE_ID\"" "$SOURCE" || fail 'Downloaded engine identity check failed.'
python3 -m py_compile "$SOURCE" || fail 'Python syntax validation failed.'
python3 "$SOURCE" --help >/dev/null || fail 'CLI self-check failed.'

[[ ! -e "$ENGINE_PATH" ]] || grep -Fq "INSTALL_ID = \"$ENGINE_ID\"" "$ENGINE_PATH" || fail 'Refusing to overwrite a non-FLASH engine.'
[[ ! -e "$COMMAND_PATH" ]] || grep -Fq 'FLASH_KALI_PRIVACY_TUNER_LAUNCHER_V1' "$COMMAND_PATH" || fail 'Refusing to overwrite a non-FLASH command.'
install -d -m 0755 "$APP_DIR" /usr/local/sbin
install -m 0755 "$SOURCE" "$ENGINE_PATH.new"
mv -f -- "$ENGINE_PATH.new" "$ENGINE_PATH"
cat > "$TMP_DIR/launcher" <<'LAUNCHER'
#!/usr/bin/env bash
# FLASH_KALI_PRIVACY_TUNER_LAUNCHER_V1
exec /usr/bin/python3 /usr/local/lib/flash-kali-privacy-tuner/flash_kali_privacy_tuner.py "$@"
LAUNCHER
install -m 0755 "$TMP_DIR/launcher" "$COMMAND_PATH.new"
mv -f -- "$COMMAND_PATH.new" "$COMMAND_PATH"
echo '[FLASH][PRIVACY] Installed flash-kali-privacy-tuner.'
if (( AUTO_APPLY )); then
    "$COMMAND_PATH" apply --profile strict
else
    echo '[FLASH][PRIVACY] Install-only; no privacy settings were changed.'
fi
