#!/usr/bin/env bash
# FLASH_PERFORMANCE_TUNER_UNINSTALLER_V1
set -Eeuo pipefail

APP_DIR="/usr/local/lib/flash-performance-tuner"
BIN="/usr/local/bin/flash-performance-tuner"
STARTUP_MANAGER_BIN="/usr/local/bin/flash-startup-manager"
CACHYOS_SCHEDULER_BIN="/usr/local/bin/flash-cachyos-scheduler"
CACHYOS_SERVICE="/etc/systemd/system/flash-cachyos-scheduler.service"
SERVICE="/etc/systemd/system/flash-performance-tuner.service"
PROFILE="/etc/profile.d/flash-performance-tuner.sh"
AUDIO_APP_DIR="/usr/local/lib/flash-audio-latency-tuner"
AUDIO_BIN="/usr/local/bin/flash-audio-latency-tuner"
AUDIO_SERVICE="/etc/systemd/user/flash-audio-latency-tuner.service"
PROCESS_BIN="/usr/local/bin/flash-process-director"
MMCSS_BIN="/usr/local/bin/flash-mmcssd"
CPU_ENGINE_APP_DIR="/usr/local/lib/flash-cpu-engine"
CPU_ENGINE_BIN="/usr/local/bin/flash-cpu-engine"
CPU_ENGINE_STATE="/var/lib/flash-cpu-engine/original-state.json"
CPU_ENGINE_TASK_STATE="/var/lib/flash-cpu-engine/thread-affinity-state.json"
PROCESS_SERVICE="flash-process-director.service"
PROCESS_SERVICE_FILE="/etc/systemd/user/$PROCESS_SERVICE"
SCHEDULER_BIN="/usr/local/bin/flash-hardware-scheduler"
SCHEDULER_SERVICE="/etc/systemd/user/flash-hardware-scheduler-dwm.service"
NOISE_SERVICE="/etc/systemd/user/flash-hardware-scheduler-noise.service"
RUNTIME_APP_DIR="/usr/local/lib/flash-linux-runtime"
RUNTIME_BIN="/usr/local/bin/flash-linux-runtime.py"
WININIT_BIN="/usr/local/bin/flash-wininit"
CSRSS_BIN="/usr/local/bin/flash-csrss"
SVCHOST_BIN="/usr/local/bin/flash-svchost"
WININIT_SERVICE="/etc/systemd/system/flash-linux-wininit.service"
CSRSS_SERVICE="/etc/systemd/system/flash-linux-csrss.service"
RUNTIME_STATE_DIR="/var/lib/flash-linux-runtime"
STATE_DIR="/var/lib/flash-performance-tuner"

info(){ printf '[FLASH][INFO] %s\n' "$*"; }
fail(){ printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }


if [[ -e "$STARTUP_MANAGER_BIN" ]] && ! grep -Fqx "# FLASH_STARTUP_MANAGER_V1" "$STARTUP_MANAGER_BIN"; then
  fail "Startup manager executable is not FLASH-owned; refusing to remove it."
fi
if [[ -e "$CACHYOS_SCHEDULER_BIN" ]] && ! grep -Fqx "# FLASH_CACHYOS_SCHEDULER_MANAGER_V1" "$CACHYOS_SCHEDULER_BIN"; then
  fail "CachyOS scheduler manager executable is not FLASH-owned; refusing to remove it."
fi
if [[ -L "$CPU_ENGINE_BIN" ]] &&
   [[ "$(readlink "$CPU_ENGINE_BIN")" != "$CPU_ENGINE_APP_DIR/flash_cpu_engine.py" ]]; then
  fail "CPU Engine command points to a different target; refusing to remove it."
fi
if [[ -e "$CPU_ENGINE_BIN" && ! -L "$CPU_ENGINE_BIN" ]] &&
   ! grep -Fqx "# FLASH_CPU_ENGINE_V1" "$CPU_ENGINE_BIN"; then
  fail "CPU Engine command is not FLASH-owned; refusing to remove it."
fi
if [[ -e "$CACHYOS_SERVICE" ]] && ! grep -Fqx "# FLASH_CACHYOS_SCHEDULER_SERVICE_V1" "$CACHYOS_SERVICE"; then
  fail "CachyOS scheduler service is not FLASH-owned; refusing to remove it."
fi
if [[ -e "$NOISE_SERVICE" ]] && ! grep -Fqx "# FLASH_HARDWARE_SCHEDULER_NOISE_V1" "$NOISE_SERVICE"; then
  fail "Scheduler noise service is not FLASH-owned; refusing to remove it."
fi

[[ $EUID -eq 0 ]] || fail "Run with sudo: sudo bash $0"
command -v systemctl >/dev/null 2>&1 || fail "systemd is required to remove the installed service."

if [[ -f "$SERVICE" ]] &&
   { ! grep -Fqx 'Description=FLASH Adaptive CPU and Memory Performance Tuner' "$SERVICE" ||
     ! grep -Fq '/usr/local/lib/flash-performance-tuner/flash-performance-tuner.py daemon' "$SERVICE"; }; then
  fail "Existing CPU service unit is not recognized as FLASH-owned; refusing to remove it."
fi

info "Restoring desktop startup entries, optional services, BORE and scx_loader configuration..."
if [[ -f "$CACHYOS_SERVICE" ]] && grep -Fqx "# FLASH_CACHYOS_SCHEDULER_SERVICE_V1" "$CACHYOS_SERVICE"; then
  systemctl disable --now flash-cachyos-scheduler.service >/dev/null 2>&1 || true
fi
if [[ -x "$APP_DIR/flash-cachyos-scheduler.py" ]]; then
  python3 "$APP_DIR/flash-cachyos-scheduler.py" restore-loader-service ||
    fail "Could not restore the original scx_loader.service state; preserving recovery data."
  python3 "$APP_DIR/flash-cachyos-scheduler.py" restore-loader-config ||
    fail "Could not safely restore the scx_loader configuration; preserving recovery data."
  python3 "$APP_DIR/flash-cachyos-scheduler.py" bore restore ||
    fail "Could not safely restore FLASH BORE settings; preserving recovery data."
fi
if [[ -d /var/lib/flash-cachyos-scheduler ]]; then
  if [[ -f /var/lib/flash-cachyos-scheduler/bore-state.json || -f /var/lib/flash-cachyos-scheduler/loader-config-state.json ]]; then
    fail "CachyOS scheduler recovery records remain; inspect conflicts before uninstalling."
  fi
fi
if [[ -x "$APP_DIR/flash-startup-manager.py" ]]; then
  python3 "$APP_DIR/flash-startup-manager.py" service-restore ||
    fail "Could not restore optional system services; preserving FLASH recovery data."
  [[ ! -e /var/lib/flash-startup-manager/services.json ]] ||
    fail "Optional service recovery records remain; resolve conflicts before uninstalling."
  declare -A STARTUP_HOMES=()
  for STARTUP_HOME in /home/* /root; do
    [[ -d "$STARTUP_HOME" ]] && STARTUP_HOMES["$STARTUP_HOME"]=1
  done
  if [[ -n "${SUDO_USER:-}" ]] && id "$SUDO_USER" >/dev/null 2>&1; then
    STARTUP_HOME="$(getent passwd "$SUDO_USER" | cut -d: -f6)"
    [[ -d "$STARTUP_HOME" ]] && STARTUP_HOMES["$STARTUP_HOME"]=1
  fi
  for STARTUP_HOME in "${!STARTUP_HOMES[@]}"; do
    if [[ -f "$STARTUP_HOME/.local/state/flash-startup-manager/state.json" ]]; then
      python3 "$APP_DIR/flash-startup-manager.py" restore --home "$STARTUP_HOME" ||
        fail "Could not restore startup entries for $STARTUP_HOME; preserving FLASH installation."
    fi
  done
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

info "Restoring the integrated Intel/AMD CPU Engine before removing it..."
if [[ -x "$CPU_ENGINE_BIN" ]]; then
  "$CPU_ENGINE_BIN" task-restore ||
    fail "CPU Engine per-thread affinity restore failed; preserving its executable and recovery state."
  if [[ -f "$CPU_ENGINE_TASK_STATE" ]]; then
    fail "CPU Engine thread-affinity records remain or contain conflicts; inspect them before uninstalling."
  fi
  "$CPU_ENGINE_BIN" restore ||
    fail "CPU Engine restore failed; preserving its executable and recovery state."
elif [[ -f "$CPU_ENGINE_STATE" || -f "$CPU_ENGINE_TASK_STATE" ]]; then
  fail "CPU Engine executable is missing while recovery data exists; preserving recovery state."
fi
if [[ -f "$CPU_ENGINE_STATE" ]]; then
  fail "CPU Engine recovery records remain after restore; inspect skipped hardware paths before uninstalling."
fi

info "Stopping FLASH Linux runtime and hardware scheduler components..."
if [[ -f "$CSRSS_SERVICE" ]] && grep -Fqx "# FLASH_LINUX_CSRSS_SERVICE_V1" "$CSRSS_SERVICE"; then
  systemctl disable --now flash-linux-csrss.service >/dev/null 2>&1 || true
fi
if [[ -f "$WININIT_SERVICE" ]] && grep -Fqx "# FLASH_LINUX_WININIT_SERVICE_V1" "$WININIT_SERVICE"; then
  systemctl disable --now flash-linux-wininit.service >/dev/null 2>&1 || true
fi

if [[ -x "$RUNTIME_BIN" ]] && ! grep -Fqx "# FLASH_LINUX_RUNTIME_V1" "$RUNTIME_BIN"; then
  fail "Runtime executable is not FLASH-owned; refusing to remove it."
fi
if [[ -x "$RUNTIME_BIN" ]]; then
  python3 /usr/local/bin/flash-linux-runtime.py svchost restore ||
    fail "Could not restore the RAM-aware systemd service-host layout; preserving FLASH runtime recovery data."
elif [[ -f "$RUNTIME_STATE_DIR/host-layout.json" ]]; then
  fail "FLASH runtime executable is missing while service-host recovery state exists; refusing to delete recovery data."
fi

if [[ -f "$SCHEDULER_SERVICE" ]] && grep -Fqx "# FLASH_HARDWARE_SCHEDULER_DWM_V1" "$SCHEDULER_SERVICE"; then
  systemctl --global disable flash-hardware-scheduler-dwm.service >/dev/null 2>&1 || true
  for USER_RUNTIME in /run/user/[0-9]*; do
    [[ -S "$USER_RUNTIME/bus" ]] || continue
    USER_UID="${USER_RUNTIME##*/}"
    USER_NAME="$(getent passwd "$USER_UID" | cut -d: -f1)"
    [[ -n "$USER_NAME" ]] || continue
    runuser -u "$USER_NAME" -- env \
      XDG_RUNTIME_DIR="$USER_RUNTIME" \
      DBUS_SESSION_BUS_ADDRESS="unix:path=$USER_RUNTIME/bus" \
      systemctl --user disable --now flash-hardware-scheduler-dwm.service >/dev/null 2>&1 || true
  done
  rm -f -- "$SCHEDULER_SERVICE"
else
  info "Custom hardware scheduler DWM unit preserved; it is not FLASH-owned."
fi

if [[ -f "$NOISE_SERVICE" ]] && grep -Fqx "# FLASH_HARDWARE_SCHEDULER_NOISE_V1" "$NOISE_SERVICE"; then
  systemctl --global disable flash-hardware-scheduler-noise.service >/dev/null 2>&1 || true
  for USER_RUNTIME in /run/user/[0-9]*; do
    [[ -S "$USER_RUNTIME/bus" ]] || continue
    USER_UID="$(basename "$USER_RUNTIME")"
    USER_NAME="$(getent passwd "$USER_UID" | cut -d: -f1)"
    [[ -n "$USER_NAME" ]] || continue
    runuser -u "$USER_NAME" -- env HOME="$(getent passwd "$USER_UID" | cut -d: -f6)" XDG_RUNTIME_DIR="$USER_RUNTIME" DBUS_SESSION_BUS_ADDRESS="unix:path=$USER_RUNTIME/bus" systemctl --user disable --now flash-hardware-scheduler-noise.service >/dev/null 2>&1 || true
  done
  if [[ -x "$APP_DIR/flash-hardware-scheduler.py" ]]; then
    while IFS=: read -r NOISE_USER _ NOISE_UID _ _ NOISE_HOME _; do
      [[ -n "$NOISE_USER" && -n "$NOISE_HOME" ]] || continue
      NOISE_STATE="$NOISE_HOME/.local/state/flash-hardware-scheduler/noise-state.json"
      [[ -f "$NOISE_STATE" ]] || continue
      [[ ! -L "$NOISE_STATE" ]] ||
        fail "Scheduler-noise state is a symlink for $NOISE_USER; inspect it before uninstalling."
      STATE_UID="$(stat -c '%u' "$NOISE_STATE")"
      [[ "$STATE_UID" == "$NOISE_UID" ]] ||
        fail "Scheduler-noise state ownership does not match $NOISE_USER; preserving recovery data."
      if [[ "$NOISE_UID" == "0" ]]; then
        HOME="$NOISE_HOME" python3 "$APP_DIR/flash-hardware-scheduler.py" noise restore ||
          fail "Could not restore scheduler-noise timer slack for root; preserving FLASH scheduler and recovery files."
      else
        runuser -u "$NOISE_USER" -- env HOME="$NOISE_HOME" \
          python3 "$APP_DIR/flash-hardware-scheduler.py" noise restore ||
          fail "Could not restore scheduler-noise timer slack for $NOISE_USER; preserving FLASH scheduler and recovery files."
      fi
    done < <(getent passwd)
  fi
  rm -f -- "$NOISE_SERVICE"
fi

if [[ -f "$SCHEDULER_BIN" ]] && grep -Fqx "# FLASH_HARDWARE_SCHEDULER_V1" "$SCHEDULER_BIN"; then
  "$SCHEDULER_BIN" interrupts restore ||
    fail "Could not restore FLASH-owned IRQ affinity; preserving hardware scheduler and recovery files."
  rm -f -- "$SCHEDULER_BIN"
elif [[ -e "$SCHEDULER_BIN" ]]; then
  info "Custom hardware scheduler binary preserved; it is not FLASH-owned."
fi

for runtime_alias in "$RUNTIME_BIN" "$WININIT_BIN" "$CSRSS_BIN" "$SVCHOST_BIN"; do
  if [[ -L "$runtime_alias" ]] &&
     [[ "$(readlink "$runtime_alias")" == "$RUNTIME_APP_DIR/flash-linux-runtime.py" ]]; then
    rm -f -- "$runtime_alias"
  elif [[ -e "$runtime_alias" ]]; then
    info "Custom FLASH runtime alias preserved: $runtime_alias"
  fi
done
if [[ -f "$WININIT_SERVICE" ]] && grep -Fqx "# FLASH_LINUX_WININIT_SERVICE_V1" "$WININIT_SERVICE"; then
  rm -f -- "$WININIT_SERVICE"
elif [[ -e "$WININIT_SERVICE" ]]; then
  info "Custom FLASH runtime unit preserved: $WININIT_SERVICE"
fi
if [[ -f "$CSRSS_SERVICE" ]] && grep -Fqx "# FLASH_LINUX_CSRSS_SERVICE_V1" "$CSRSS_SERVICE"; then
  rm -f -- "$CSRSS_SERVICE"
elif [[ -e "$CSRSS_SERVICE" ]]; then
  info "Custom FLASH runtime unit preserved: $CSRSS_SERVICE"
fi
rm -rf -- "$RUNTIME_APP_DIR"
if [[ ! -e "$RUNTIME_STATE_DIR/host-layout.json" ]]; then
  rm -rf -- "$RUNTIME_STATE_DIR" /run/flash-linux-runtime
fi
systemctl daemon-reload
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

if [[ -L "$MMCSS_BIN" ]] &&
   [[ "$(readlink "$MMCSS_BIN")" == "$APP_DIR/flash-process-director.py" ]]; then
  rm -f -- "$MMCSS_BIN"
elif [[ -e "$MMCSS_BIN" || -L "$MMCSS_BIN" ]]; then
  info "Custom MMCSS command preserved: $MMCSS_BIN"
fi

if [[ -L "$CPU_ENGINE_BIN" ]] &&
   [[ "$(readlink "$CPU_ENGINE_BIN")" == "$CPU_ENGINE_APP_DIR/flash_cpu_engine.py" ]]; then
  rm -f -- "$CPU_ENGINE_BIN"
elif [[ -e "$CPU_ENGINE_BIN" ]]; then
  info "Custom CPU Engine command preserved: $CPU_ENGINE_BIN"
fi
if [[ -f "$CPU_ENGINE_APP_DIR/flash_cpu_engine.py" ]]; then
  grep -Fqx "# FLASH_CPU_ENGINE_V1" "$CPU_ENGINE_APP_DIR/flash_cpu_engine.py" ||
    fail "CPU Engine source is not FLASH-owned; refusing to remove its directory."
  rm -rf -- "$CPU_ENGINE_APP_DIR"
fi
rmdir /var/lib/flash-cpu-engine 2>/dev/null || true

rm -f -- "$BIN" "$STARTUP_MANAGER_BIN" "$CACHYOS_SCHEDULER_BIN" "$CACHYOS_SERVICE" "$SERVICE" "$PROFILE" /etc/default/flash-performance-tuner
rm -rf -- /var/lib/flash-startup-manager /var/lib/flash-cachyos-scheduler
rm -rf -- "$APP_DIR" "$STATE_DIR" /run/flash-performance-tuner
systemctl daemon-reload
info "FLASH Adaptive Performance Tuner removed; custom services and system packages were preserved."
