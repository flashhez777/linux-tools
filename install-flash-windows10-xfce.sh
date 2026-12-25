#!/usr/bin/env bash
# FLASH_WINDOWS10_XFCE_INSTALLER_COMPAT_V1
# Backward-compatible entry point; delegates to the current Kali OLED installer.
set -Eeuo pipefail

(( EUID != 0 )) || { printf '[FLASH][ERROR] Run as your normal desktop user, not root or sudo.\n' >&2; exit 1; }

tools_ref="$(printenv FLASH_LINUX_TOOLS_REF 2>/dev/null || true)"
[[ -n "$tools_ref" ]] || tools_ref="main"
[[ "$tools_ref" =~ ^[A-Za-z0-9._/-]+$ ]] || { printf '[FLASH][ERROR] Invalid FLASH_LINUX_TOOLS_REF.\n' >&2; exit 1; }

tmp="$(mktemp)"
trap 'rm -f -- "$tmp"' EXIT

url="https://raw.githubusercontent.com/flashhez777/linux-tools/$tools_ref/install-flash-oled-kali.sh"
curl -fsSL --retry 3 --connect-timeout 15 --max-time 180 \
  --proto '=https' --tlsv1.2 "$url" -o "$tmp"

bash -n "$tmp"
bash "$tmp" --desktop xfce --motion balanced "$@"
