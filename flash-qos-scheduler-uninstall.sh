#!/usr/bin/env bash
# FLASH_QOS_SCHEDULER_UNINSTALLER_V1
set -Eeuo pipefail

readonly APP_PATH="/usr/local/sbin/flash-qos-scheduler"
readonly UNIT_PATH="/etc/systemd/system/flash-qos-scheduler.service"
readonly CONFIG_PATH="/etc/default/flash-qos-scheduler"
readonly MODULES_FILE="/etc/modules-load.d/flash-qos-scheduler.conf"

log(){ printf '[FLASH][QOS][INFO] %s\n' "$*"; }
fail(){ printf '[FLASH][QOS][ERROR] %s\n' "$*" >&2; exit 1; }

[[ \${EUID:-$(id -u)} -eq 0 ]] || fail "Run with sudo."
if [[ -L "$APP_PATH" ]]; then
  fail "The installed executable is a symbolic link; refusing to run or remove it."
fi
if [[ -e "$APP_PATH" ]] && ! grep -Fq 'FLASH_QOS_SCHEDULER_V1' "$APP_PATH"; then
  fail "The installed executable is not FLASH-owned; refusing to run or remove it."
fi
if [[ -e "$UNIT_PATH" ]] && ! grep -Fqx '# FLASH_QOS_SCHEDULER_SERVICE_V1' "$UNIT_PATH"; then
  fail "The installed systemd unit is not FLASH-owned; refusing to remove it."
fi

if systemctl list-unit-files flash-qos-scheduler.service --no-legend 2>/dev/null | grep -q flash-qos-scheduler.service; then
  systemctl disable --now flash-qos-scheduler.service || fail "Could not stop/disable flash-qos-scheduler; leaving installed files and recovery state intact."
fi
if [[ -x "$APP_PATH" ]]; then
  "$APP_PATH" restore || fail "Could not safely restore FLASH-owned qdisc state; recovery files have been preserved."
fi
if [[ -e "$UNIT_PATH" ]]; then
  rm -f -- "$UNIT_PATH"
fi
if [[ -e "$MODULES_FILE" ]] && grep -Fqx "# FLASH_QOS_MODULES_LOAD_V1" "$MODULES_FILE"; then
  rm -f -- "$MODULES_FILE"
fi
systemctl daemon-reload
rm -f -- "$APP_PATH"
# The user configuration is intentionally retained for audit/reinstallation.
rmdir /var/lib/flash-qos-scheduler 2>/dev/null || true
log "Removed FLASH QoS service and executable. Preserved $CONFIG_PATH."
