#!/usr/bin/env bash
set -Eeuo pipefail

TARGET="/usr/local/bin/flash-hardware-scheduler"
DWM_UNIT="/usr/local/lib/systemd/user/flash-hardware-scheduler-dwm.service"
if [[ "${EUID}" -ne 0 ]]; then
  echo "Run this uninstaller with sudo." >&2
  exit 1
fi
if [[ ! -e "${TARGET}" ]]; then
  echo "FLASH Hardware Scheduler is not installed; nothing to remove."
  exit 0
fi
if [[ ! -f "${TARGET}" ]] || ! grep -q '^# FLASH_HARDWARE_SCHEDULER_V1$' "${TARGET}"; then
  echo "Refusing to remove ${TARGET}: FLASH ownership marker is missing." >&2
  exit 1
fi
if [[ -x "${TARGET}" ]]; then
  if ! "${TARGET}" interrupts restore; then
    echo "IRQ restoration was incomplete; preserving scheduler binary and state for recovery." >&2
    exit 1
  fi
fi
if [[ -f "${DWM_UNIT}" ]] && grep -q '^# FLASH_HARDWARE_SCHEDULER_DWM_V1$' "${DWM_UNIT}"; then
  if [[ -n "${SUDO_USER:-}" && "${SUDO_USER}" != "root" ]]; then
    USER_UID="$(id -u "${SUDO_USER}")"
    USER_RUNTIME="/run/user/${USER_UID}"
    if [[ -S "${USER_RUNTIME}/bus" ]]; then
      runuser -u "${SUDO_USER}" -- env \
        XDG_RUNTIME_DIR="${USER_RUNTIME}" \
        DBUS_SESSION_BUS_ADDRESS="unix:path=${USER_RUNTIME}/bus" \
        systemctl --user disable --now flash-hardware-scheduler-dwm.service >/dev/null 2>&1 || true
    fi
  fi
  rm -- "${DWM_UNIT}"
fi
rm -- "${TARGET}"
if command -v systemctl >/dev/null 2>&1; then systemctl daemon-reload >/dev/null 2>&1 || true; fi
echo "FLASH Hardware Scheduler removed. FLASH-owned IRQ affinities were restored where still unchanged; external changes were preserved."
