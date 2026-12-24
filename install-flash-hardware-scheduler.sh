#!/usr/bin/env bash
set -Eeuo pipefail

FLASH_RAW_BASE="${FLASH_RAW_BASE:-https://raw.githubusercontent.com/flashhez777/linux-tools/main}"
TARGET="/usr/local/bin/flash-hardware-scheduler"
PYTHON_BIN="$(command -v python3 || true)"

if [[ "${EUID}" -ne 0 ]]; then
  echo "Run this installer with sudo: sudo bash install-flash-hardware-scheduler.sh" >&2
  exit 1
fi
if [[ -z "${PYTHON_BIN}" ]]; then
  echo "Python 3 is required; no files were changed." >&2
  exit 1
fi
if ! command -v curl >/dev/null 2>&1; then
  echo "curl is required to download the scheduler; no files were changed." >&2
  exit 1
fi

TMP_DIR="$(mktemp -d /tmp/flash-hardware-scheduler.XXXXXX)"
cleanup() { rm -rf -- "${TMP_DIR}"; }
trap cleanup EXIT

SOURCE="${TMP_DIR}/flash-hardware-scheduler.py"
DWM_UNIT="${TMP_DIR}/flash-hardware-scheduler-dwm.service"
curl -fsSL --retry 3 --proto '=https' --tlsv1.2 \
  "${FLASH_RAW_BASE}/flash-hardware-scheduler.py" -o "${SOURCE}"
curl -fsSL --retry 3 --proto '=https' --tlsv1.2 \
  "${FLASH_RAW_BASE}/systemd/user/flash-hardware-scheduler-dwm.service" -o "${DWM_UNIT}"
"${PYTHON_BIN}" -m py_compile "${SOURCE}"
grep -q '^# FLASH_HARDWARE_SCHEDULER_V1$' "${SOURCE}"
grep -q '^# FLASH_HARDWARE_SCHEDULER_DWM_V1$' "${DWM_UNIT}" || {
  echo "DWM unit ownership marker missing; no files were installed." >&2
  exit 1
}

install -o root -g root -m 0755 "${SOURCE}" "${TMP_DIR}/flash-hardware-scheduler"
install -d -o root -g root -m 0755 /usr/local/bin /usr/local/lib/systemd/user
mv -f -- "${TMP_DIR}/flash-hardware-scheduler" "${TARGET}"
install -o root -g root -m 0644 "${DWM_UNIT}" /usr/local/lib/systemd/user/flash-hardware-scheduler-dwm.service

"${TARGET}" --version
systemctl --user daemon-reload >/dev/null 2>&1 || true
echo "FLASH Hardware Scheduler installed: ${TARGET}"
echo "Read-only hardware report: flash-hardware-scheduler hardware"
echo "CPU idle / C-state report: flash-hardware-scheduler idle"
echo "Interrupt status:          flash-hardware-scheduler interrupts status"
echo "Preview IRQ placement:     sudo flash-hardware-scheduler interrupts plan"
echo "DWM user service:          systemctl --user enable --now flash-hardware-scheduler-dwm.service"
echo "Launch a workload:         flash-hardware-scheduler run --profile compute -- <command> [args...]"
echo "Idle-priority workload:    flash-hardware-scheduler run --profile idle -- <command> [args...]"
echo "Uninstall:                 sudo bash uninstall-flash-hardware-scheduler.sh"

# When installed through sudo from a live desktop session, try enabling only
# the invoking desktop user's service. A headless/TTY install remains manual.
if [[ -n "${SUDO_USER:-}" && "${SUDO_USER}" != "root" ]]; then
  USER_UID="$(id -u "${SUDO_USER}")"
  USER_RUNTIME="/run/user/${USER_UID}"
  if [[ -S "${USER_RUNTIME}/bus" ]]; then
    if runuser -u "${SUDO_USER}" -- env \
      XDG_RUNTIME_DIR="${USER_RUNTIME}" \
      DBUS_SESSION_BUS_ADDRESS="unix:path=${USER_RUNTIME}/bus" \
      systemctl --user enable --now flash-hardware-scheduler-dwm.service; then
      echo "FLASH DWM watcher enabled for ${SUDO_USER}."
    else
      echo "Could not enable the DWM watcher automatically; use the command above in the desktop session."
    fi
  fi
fi
