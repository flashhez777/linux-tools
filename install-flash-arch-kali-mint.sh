#!/usr/bin/env bash
# FLASH_ARCH_KALI_MINT_OLED_COMPAT_V1
# Backward-compatible entry point; all installation logic lives in install-flash-oled-kali.sh.
set -Eeuo pipefail

usage() {
  cat <<'HELP'
FLASH ARCH × KALI × LINUX MINT — COMPATIBILITY INSTALLER

This legacy entry point delegates to the current installer:
  install-flash-oled-kali.sh

Usage:
  bash install-flash-arch-kali-mint.sh [--desktop auto|xfce|plasma|gnome|cinnamon|mate]
                                      [--motion full|balanced|reduced]
                                      [--wallpaper oled|keep]
                                      [--skip-dependencies]

The current installer preserves the native Kali desktop and supports Kali,
Arch Linux, Debian, Ubuntu and Linux Mint. Run as your normal desktop user.
HELP
}

case "${1:-}" in
  -h|--help|help) usage; exit 0 ;;
esac

repo_ref="$(printenv FLASH_LINUX_TOOLS_REF 2>/dev/null || true)"
[[ -n "$repo_ref" ]] || repo_ref="main"
[[ "$repo_ref" =~ ^[A-Za-z0-9][A-Za-z0-9._/-]*$ && "$repo_ref" != *..* && "$repo_ref" != */ ]] || {
  printf '[FLASH][ERROR] Invalid FLASH_LINUX_TOOLS_REF.\n' >&2
  exit 1
}

tmp="$(mktemp "${TMPDIR:-/tmp}/flash-kali-oled-installer.XXXXXX")"
trap 'rm -f -- "$tmp"' EXIT

url="https://raw.githubusercontent.com/flashhez777/linux-tools/$repo_ref/install-flash-oled-kali.sh"
curl --fail --location --silent --show-error --retry 3 \
  --connect-timeout 15 --max-time 180 --proto '=https' --tlsv1.2 \
  "$url" -o "$tmp" || {
    printf '[FLASH][ERROR] Could not download the current Kali OLED installer.\n' >&2
    exit 1
  }

grep -Fqx '# FLASH_ARCH_KALI_MINT_OLED_INSTALLER_V1' "$tmp" || {
  printf '[FLASH][ERROR] Downloaded installer identity check failed.\n' >&2
  exit 1
}
grep -Fq 'migrate_legacy_windows_profile() {' "$tmp" || {
  printf '[FLASH][ERROR] Downloaded installer is missing the legacy migration workflow.\n' >&2
  exit 1
}
bash -n "$tmp" || {
  printf '[FLASH][ERROR] Downloaded installer failed Bash syntax validation.\n' >&2
  exit 1
}

bash "$tmp" "$@"
