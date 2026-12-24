#!/usr/bin/env bash
# FLASH_PERFORMANCE_TUNER_UNINSTALLER_V1
set -Eeuo pipefail

APP_DIR="/usr/local/lib/flash-performance-tuner"
BIN="/usr/local/bin/flash-performance-tuner"
SERVICE="/etc/systemd/system/flash-performance-tuner.service"
PROFILE="/etc/profile.d/flash-performance-tuner.sh"
AUDIO_APP_DIR="/usr/local/lib/flash-audio-latency-tuner"
AUDIO_BIN="/usr/local/bin/flash-audio-latency-tuner"
AUDIO_SERVICE="/etc/systemd/user/flash-audio-latency-tuner.service"
PROCESS_BIN="/usr/local/bin/flash-process-director"
PROCESS_SERVICE="flash-process-director.service"
PROCESS_SERVICE_FILE="/etc/systemd/user/$PROCESS_SERVICE"
STATE_DIR="/var/lib/flash-performance-tuner"

info(){ printf '[FLASH][INFO] %s\n' "$*"; }
fail(){ printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }

[[ $EUID -eq 0 ]] || fail "Run with sudo: sudo bash $0"
command -v systemctl >/dev/null 2>&1 || fail "systemd is required to remove the installed service."

if [[ -f "$SERVICE" ]] &&
   { ! grep -Fqx 'Description=FLASH Adaptive CPU and Memory Performance Tuner' "$SERVICE" ||
     ! grep -Fq '/usr/local/lib/flash-performance-tuner/flash-performance-tuner.py daemon' "$SERVICE"; }; then
  fail "Existing CPU service unit is not recognized as FLASH-owned; refusing to remove it."
fi

info "Stopping the root background service and restoring FLASH-owned runtime settings..."
systemctl disable --now flash-performance-tuner.service >/dev/null 2>&1 || true
if [[ -x "$APP_DIR/flash-performance-tuner.py" ]]; then
  python3 "$APP_DIR/flash-performance-tuner.py" restore ||
    fail "Could not restore FLASH CPU settings; preserving installation and recovery data."
  python3 "$APP_DIR/flash-performance-tuner.py" release-takeover ||
    fail "Could not restore original power-manager states; preserving FLASH recovery data."
elif [[ -f "$STATE_DIR/manager-takeover.json" ]]; then
  fail "CPU engine is missing but power-manager recovery data exists; refusing to delete recovery data."
fi

if [[ -f "$AUDIO_SERVICE" ]] && grep -Fqx '# FLASH_AUDIO_LATENCY_TUNER_SERVICE_V1' "$AUDIO_SERVICE"; then
  systemctl --global disable flash-audio-latency-tuner.service >/dev/null 2>&1 || true
  if [[ -n "${SUDO_USER:-}" ]] && id "$SUDO_USER" >/dev/null 2>&1; then
    AUDIO_UID="$(id -u "$SUDO_USER")"
    if [[ -S "/run/user/$AUDIO_UID/bus" ]]; then
      runuser -u "$SUDO_USER" -- env \
        XDG_RUNTIME_DIR="/run/user/$AUDIO_UID" \
        DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$AUDIO_UID/bus" \
        systemctl --user disable --now flash-audio-latency-tuner.service >/dev/null 2>&1 || true
    fi
  fi
  rm -f -- "$AUDIO_SERVICE" "$AUDIO_BIN"
  rm -rf -- "$AUDIO_APP_DIR"
fi

if [[ -f "$PROCESS_SERVICE_FILE" ]] && grep -Fqx '# FLASH_PROCESS_DIRECTOR_SERVICE_V1' "$PROCESS_SERVICE_FILE"; then
  systemctl --global disable "$PROCESS_SERVICE" >/dev/null 2>&1 || true
  if [[ -n "${SUDO_USER:-}" ]] && id "$SUDO_USER" >/dev/null 2>&1; then
    PROCESS_UID="$(id -u "$SUDO_USER")"
    PROCESS_HOME="$(getent passwd "$SUDO_USER" | cut -d: -f6)"
    if [[ -S "/run/user/$PROCESS_UID/bus" ]]; then
      runuser -u "$SUDO_USER" -- env \
        HOME="$PROCESS_HOME" \
        XDG_RUNTIME_DIR="/run/user/$PROCESS_UID" \
        DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$PROCESS_UID/bus" \
        systemctl --user disable --now "$PROCESS_SERVICE" >/dev/null 2>&1 || true
    fi
    if [[ -x "$APP_DIR/flash-process-director.py" ]]; then
      runuser -u "$SUDO_USER" -- env HOME="$PROCESS_HOME" \
        python3 "$APP_DIR/flash-process-director.py" restore >/dev/null 2>&1 || true
    fi
  fi
  rm -f -- "$PROCESS_SERVICE_FILE" "$PROCESS_BIN"
fi

rm -f -- "$BIN" "$SERVICE" "$PROFILE" /etc/default/flash-performance-tuner
rm -rf -- "$APP_DIR" "$STATE_DIR" /run/flash-performance-tuner
systemctl daemon-reload
info "FLASH Adaptive Performance Tuner removed; custom services and system packages were preserved."
