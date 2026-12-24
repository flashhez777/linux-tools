#!/usr/bin/env bash
# FLASH_PERFORMANCE_TUNER_INSTALLER_V1
set -Eeuo pipefail

REPO="${FLASH_RAW_BASE:-https://raw.githubusercontent.com/flashhez777/linux-tools/main}"
REPO="${REPO%/}"
case "$REPO" in
  https://raw.githubusercontent.com/flashhez777/linux-tools/*) ;;
  *) printf '[FLASH][ERROR] FLASH_RAW_BASE must use the official linux-tools raw GitHub path.\\n' >&2; exit 1 ;;
esac
APP_DIR="/usr/local/lib/flash-performance-tuner"
BIN="/usr/local/bin/flash-performance-tuner"
STARTUP_MANAGER_BIN="/usr/local/bin/flash-startup-manager"
CACHYOS_SCHEDULER_BIN="/usr/local/bin/flash-cachyos-scheduler"
CACHYOS_SERVICE="/etc/systemd/system/flash-cachyos-scheduler.service"
SERVICE="/etc/systemd/system/flash-performance-tuner.service"
PROFILE="/etc/profile.d/flash-performance-tuner.sh"
AUDIO_APP_DIR="/usr/local/lib/flash-audio-latency-tuner"
AUDIO_BIN="/usr/local/bin/flash-audio-latency-tuner"
AUDIO_SERVICE_DIR="/etc/systemd/user"
AUDIO_SERVICE="$AUDIO_SERVICE_DIR/flash-audio-latency-tuner.service"
PROCESS_BIN="/usr/local/bin/flash-process-director"
MMCSS_BIN="/usr/local/bin/flash-mmcssd"
CPU_ENGINE_APP_DIR="/usr/local/lib/flash-cpu-engine"
CPU_ENGINE_BIN="/usr/local/bin/flash-cpu-engine"
PROCESS_SERVICE="flash-process-director.service"
PROCESS_SERVICE_DIR="/etc/systemd/user"
PROCESS_SERVICE_FILE="$PROCESS_SERVICE_DIR/$PROCESS_SERVICE"
SCHEDULER_BIN="/usr/local/bin/flash-hardware-scheduler"
SCHEDULER_SERVICE_DIR="/etc/systemd/user"
SCHEDULER_SERVICE="$SCHEDULER_SERVICE_DIR/flash-hardware-scheduler-dwm.service"
NOISE_SERVICE="$SCHEDULER_SERVICE_DIR/flash-hardware-scheduler-noise.service"
RUNTIME_APP_DIR="/usr/local/lib/flash-linux-runtime"
RUNTIME_BIN="/usr/local/bin/flash-linux-runtime.py"
WININIT_BIN="/usr/local/bin/flash-wininit"
CSRSS_BIN="/usr/local/bin/flash-csrss"
SVCHOST_BIN="/usr/local/bin/flash-svchost"
WININIT_SERVICE="/etc/systemd/system/flash-linux-wininit.service"
CSRSS_SERVICE="/etc/systemd/system/flash-linux-csrss.service"
TMP="$(mktemp -d)"
trap 'rm -rf -- "$TMP"' EXIT

info(){ printf '[FLASH][INFO] %s\n' "$*"; }
warn(){ printf '[FLASH][WARN] %s\n' "$*" >&2; }
fail(){ printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }

[[ $EUID -eq 0 ]] || fail "Run with sudo: sudo bash $0"
[[ -r /etc/os-release ]] || fail "Cannot identify the operating system."
# shellcheck disable=SC1091
. /etc/os-release
case " ${ID:-} ${ID_LIKE:-} " in
  *kali*|*debian*) ;;
  *) fail "This installer supports Kali Linux and Debian-family systems only." ;;
esac
command -v python3 >/dev/null 2>&1 || fail "python3 is required."
command -v systemctl >/dev/null 2>&1 || fail "systemd is required."

if [[ -f "$SERVICE" ]] &&
   { ! grep -Fqx 'Description=FLASH Adaptive CPU and Memory Performance Tuner' "$SERVICE" ||
     ! grep -Fq '/usr/local/lib/flash-performance-tuner/flash-performance-tuner.py daemon' "$SERVICE"; }; then
  fail "Existing CPU service unit is not recognized as FLASH-owned; refusing to replace it."
fi

if [[ -e "$WININIT_SERVICE" ]] && ! grep -Fqx "# FLASH_LINUX_WININIT_SERVICE_V1" "$WININIT_SERVICE"; then
  fail "Existing wininit unit is not FLASH-owned; refusing to replace it."
fi
if [[ -e "$CSRSS_SERVICE" ]] && ! grep -Fqx "# FLASH_LINUX_CSRSS_SERVICE_V1" "$CSRSS_SERVICE"; then
  fail "Existing csrss unit is not FLASH-owned; refusing to replace it."
fi
if [[ -e "$SCHEDULER_BIN" ]] && ! grep -Fqx "# FLASH_HARDWARE_SCHEDULER_V1" "$SCHEDULER_BIN"; then
  fail "Existing hardware scheduler binary is not FLASH-owned; refusing to replace it."
fi
if [[ -e "$CPU_ENGINE_BIN" || -L "$CPU_ENGINE_BIN" ]]; then
  if [[ -L "$CPU_ENGINE_BIN" ]]; then
    [[ "$(readlink "$CPU_ENGINE_BIN")" == "$CPU_ENGINE_APP_DIR/flash_cpu_engine.py" ]] ||
      fail "Existing CPU Engine command points to a different target; refusing to replace it."
  elif ! grep -Fqx "# FLASH_CPU_ENGINE_V1" "$CPU_ENGINE_BIN"; then
    fail "Existing CPU Engine command is not FLASH-owned; refusing to replace it."
  fi
fi
if [[ -e "$MMCSS_BIN" || -L "$MMCSS_BIN" ]]; then
  if [[ -L "$MMCSS_BIN" ]]; then
    [[ "$(readlink "$MMCSS_BIN")" == "$APP_DIR/flash-process-director.py" ]] ||
      warn "Custom MMCSS command preserved: $MMCSS_BIN"
  elif ! grep -Fqx "# FLASH_PROCESS_DIRECTOR_V1" "$MMCSS_BIN"; then
    warn "Custom MMCSS command preserved: $MMCSS_BIN"
  fi
fi
if [[ -e "$STARTUP_MANAGER_BIN" ]] && ! grep -Fqx "# FLASH_STARTUP_MANAGER_V1" "$STARTUP_MANAGER_BIN"; then
  fail "Existing startup manager is not FLASH-owned; refusing to replace it."
fi
if [[ -e "$CACHYOS_SCHEDULER_BIN" ]] && ! grep -Fqx "# FLASH_CACHYOS_SCHEDULER_MANAGER_V1" "$CACHYOS_SCHEDULER_BIN"; then
  fail "Existing CachyOS scheduler manager is not FLASH-owned; refusing to replace it."
fi
if [[ -e "$CACHYOS_SERVICE" ]] && ! grep -Fqx "# FLASH_CACHYOS_SCHEDULER_SERVICE_V1" "$CACHYOS_SERVICE"; then
  fail "Existing CachyOS scheduler service is not FLASH-owned; refusing to replace it."
fi
if [[ -e "$NOISE_SERVICE" ]] && ! grep -Fqx "# FLASH_HARDWARE_SCHEDULER_NOISE_V1" "$NOISE_SERVICE"; then
  warn "Custom scheduler noise user unit exists; it will be preserved and not enabled by FLASH."
fi
if [[ -e "$RUNTIME_BIN" ]] && ! grep -Fqx "# FLASH_LINUX_RUNTIME_V1" "$RUNTIME_BIN"; then
  fail "Existing Linux runtime binary is not FLASH-owned; refusing to replace it."
fi
for runtime_alias in "$WININIT_BIN" "$CSRSS_BIN" "$SVCHOST_BIN"; do
  if [[ -L "$runtime_alias" ]] && [[ "$(readlink "$runtime_alias")" != "$RUNTIME_APP_DIR/flash-linux-runtime.py" ]]; then
    fail "Custom FLASH runtime alias preserved; refusing to overwrite: $runtime_alias"
  fi
  if [[ -e "$runtime_alias" && ! -L "$runtime_alias" ]] && ! grep -Fqx "# FLASH_LINUX_RUNTIME_V1" "$runtime_alias"; then
    fail "Custom FLASH runtime alias preserved; refusing to overwrite: $runtime_alias"
  fi
done
if [[ -e "$SCHEDULER_SERVICE" ]] && ! grep -Fqx "# FLASH_HARDWARE_SCHEDULER_DWM_V1" "$SCHEDULER_SERVICE"; then
  warn "Custom hardware scheduler DWM unit exists; it will be preserved."
fi

RESPECT_POWER_MANAGERS=0
while (($#)); do
  case "$1" in
    --respect-power-managers)
      RESPECT_POWER_MANAGERS=1
      ;;
    --help|-h)
      cat <<'USAGE'
FLASH Adaptive Performance Tuner installer

  sudo bash flash-performance-tuner-install.sh
  sudo bash flash-performance-tuner-install.sh --respect-power-managers

--respect-power-managers installs/enables the boot service without stopping,
masking or disabling TLP, power-profiles-daemon, auto-cpufreq, tuned, or other
external CPU power managers. The runtime tuner continues telemetry, memory and
worker recommendations, and applies CPUFreq only when no other manager owns it.
USAGE
      exit 0
      ;;
    *)
      fail "Unknown option: $1"
      ;;
  esac
  shift
done

if command -v curl >/dev/null 2>&1; then
  FETCH=(curl -fsSL --retry 3 --connect-timeout 15 --max-time 180 -H 'Cache-Control: no-cache' -H 'Pragma: no-cache')
elif command -v wget >/dev/null 2>&1; then
  FETCH=(wget -qO-)
else
  fail "Install curl or wget, then rerun this installer."
fi

if [[ -f "$PROCESS_SERVICE_FILE" ]] &&
   ! grep -Fqx '# FLASH_PROCESS_DIRECTOR_SERVICE_V1' "$PROCESS_SERVICE_FILE"; then
  warn "A custom process director user unit exists; it will be preserved and not enabled by FLASH."
fi

info "Downloading and validating the performance engine..."
"${FETCH[@]}" "$REPO/flash-performance-tuner.py?flash_cache=engine-v1" > "$TMP/flash-performance-tuner.py"
"${FETCH[@]}" "$REPO/flash-startup-manager.py" > "$TMP/flash-startup-manager.py"
"${FETCH[@]}" "$REPO/flash-cachyos-scheduler.py" > "$TMP/flash-cachyos-scheduler.py"
"${FETCH[@]}" "$REPO/systemd/flash-cachyos-scheduler.service" > "$TMP/flash-cachyos-scheduler.service"
"${FETCH[@]}" "$REPO/systemd/flash-performance-tuner.service" > "$TMP/flash-performance-tuner.service"
"${FETCH[@]}" "$REPO/flash-audio-latency-tuner.py" > "$TMP/flash-audio-latency-tuner.py"
"${FETCH[@]}" "$REPO/systemd/user/flash-audio-latency-tuner.service" > "$TMP/flash-audio-latency-tuner.service"
"${FETCH[@]}" "$REPO/flash-process-director.py" > "$TMP/flash-process-director.py"
"${FETCH[@]}" "$REPO/flash-kali-cpu-engine/flash_cpu_engine.py?flash_cache=cpu-engine-v1" > "$TMP/flash_cpu_engine.py"
"${FETCH[@]}" "$REPO/systemd/user/flash-process-director.service" > "$TMP/flash-process-director.service"
"${FETCH[@]}" "$REPO/flash_vain_viewer_core.py" > "$TMP/flash_vain_viewer_core.py"
"${FETCH[@]}" "$REPO/flash-hardware-scheduler.py" > "$TMP/flash-hardware-scheduler.py"
"${FETCH[@]}" "$REPO/systemd/user/flash-hardware-scheduler-dwm.service" > "$TMP/flash-hardware-scheduler-dwm.service"
"${FETCH[@]}" "$REPO/systemd/user/flash-hardware-scheduler-noise.service" > "$TMP/flash-hardware-scheduler-noise.service"
"${FETCH[@]}" "$REPO/flash-linux-runtime.py" > "$TMP/flash-linux-runtime.py"
"${FETCH[@]}" "$REPO/systemd/flash-linux-wininit.service" > "$TMP/flash-linux-wininit.service"
"${FETCH[@]}" "$REPO/systemd/flash-linux-csrss.service" > "$TMP/flash-linux-csrss.service"
[[ -s "$TMP/flash-performance-tuner.py" ]] || fail "Performance engine download is empty."
[[ -s "$TMP/flash-startup-manager.py" ]] || fail "Startup manager download is empty."
[[ -s "$TMP/flash-cachyos-scheduler.py" ]] || fail "CachyOS scheduler manager download is empty."
[[ -s "$TMP/flash-cachyos-scheduler.service" ]] || fail "CachyOS scheduler service download is empty."
[[ -s "$TMP/flash-hardware-scheduler-noise.service" ]] || fail "Hardware scheduler noise service download is empty."
[[ -s "$TMP/flash-performance-tuner.service" ]] || fail "systemd unit download is empty."
[[ -s "$TMP/flash-audio-latency-tuner.py" ]] || fail "Audio latency engine download is empty."
[[ -s "$TMP/flash-audio-latency-tuner.service" ]] || fail "Audio latency user service download is empty."
[[ -s "$TMP/flash-process-director.py" ]] || fail "Process director engine download is empty."
[[ -s "$TMP/flash-process-director.service" ]] || fail "Process director user service download is empty."
[[ -s "$TMP/flash_cpu_engine.py" ]] || fail "FLASH CPU Engine download is empty."
[[ -s "$TMP/flash_vain_viewer_core.py" ]] || fail "VAIN hardware viewer core download is empty."
[[ -s "$TMP/flash-hardware-scheduler.py" ]] || fail "Hardware scheduler download is empty."
[[ -s "$TMP/flash-hardware-scheduler-dwm.service" ]] || fail "Hardware scheduler DWM unit download is empty."
[[ -s "$TMP/flash-linux-runtime.py" ]] || fail "FLASH Linux runtime download is empty."
[[ -s "$TMP/flash-linux-wininit.service" ]] || fail "FLASH wininit compatibility unit download is empty."
[[ -s "$TMP/flash-linux-csrss.service" ]] || fail "FLASH csrss compatibility unit download is empty."
python3 -m py_compile "$TMP/flash-performance-tuner.py" "$TMP/flash-startup-manager.py" "$TMP/flash-cachyos-scheduler.py" "$TMP/flash-audio-latency-tuner.py" "$TMP/flash-process-director.py" "$TMP/flash_cpu_engine.py" "$TMP/flash_vain_viewer_core.py" "$TMP/flash-hardware-scheduler.py" "$TMP/flash-linux-runtime.py" || fail "Python syntax validation failed."
grep -Fq '# FLASH_PERFORMANCE_TUNER_ENGINE_V1' "$TMP/flash-performance-tuner.py" || fail "Adaptive CPU engine identity check failed; the cache-busted download did not contain the expected FLASH engine marker."
grep -Fqx '# FLASH_STARTUP_MANAGER_V1' "$TMP/flash-startup-manager.py" || fail "Startup manager identity check failed."
grep -Fqx '# FLASH_CACHYOS_SCHEDULER_MANAGER_V1' "$TMP/flash-cachyos-scheduler.py" || fail "CachyOS scheduler manager identity check failed."
grep -Fqx '# FLASH_CACHYOS_SCHEDULER_SERVICE_V1' "$TMP/flash-cachyos-scheduler.service" || fail "CachyOS scheduler service identity check failed."
grep -Fqx '# FLASH_HARDWARE_SCHEDULER_NOISE_V1' "$TMP/flash-hardware-scheduler-noise.service" || fail "Hardware scheduler noise service identity check failed."
grep -q "FLASH Adaptive CPU and Memory Performance Tuner" "$TMP/flash-performance-tuner.service" || fail "systemd unit identity check failed."
grep -Fq '# FLASH_AUDIO_LATENCY_TUNER_V1' "$TMP/flash-audio-latency-tuner.py" || fail "Audio engine identity check failed."
grep -Fq '# FLASH_AUDIO_LATENCY_TUNER_SERVICE_V1' "$TMP/flash-audio-latency-tuner.service" || fail "Audio user service identity check failed."
grep -Fq '# FLASH_PROCESS_DIRECTOR_V1' "$TMP/flash-process-director.py" || fail "Process director identity check failed."
grep -Fq '# FLASH_PROCESS_DIRECTOR_SERVICE_V1' "$TMP/flash-process-director.service" || fail "Process director user service identity check failed."
grep -Fqx '# FLASH_CPU_ENGINE_V1' "$TMP/flash_cpu_engine.py" || fail "CPU Engine identity check failed."
grep -Fq 'def identify_cpu_platform' "$TMP/flash_vain_viewer_core.py" || fail "VAIN hardware viewer core validation failed."
grep -Fqx "# FLASH_HARDWARE_SCHEDULER_V1" "$TMP/flash-hardware-scheduler.py" || fail "Hardware scheduler identity validation failed."
grep -Fqx "# FLASH_HARDWARE_SCHEDULER_DWM_V1" "$TMP/flash-hardware-scheduler-dwm.service" || fail "Hardware scheduler DWM unit identity validation failed."
grep -Fqx "# FLASH_LINUX_RUNTIME_V1" "$TMP/flash-linux-runtime.py" || fail "Linux runtime identity validation failed."
grep -Fqx "# FLASH_LINUX_WININIT_SERVICE_V1" "$TMP/flash-linux-wininit.service" || fail "Wininit unit identity validation failed."
grep -Fqx "# FLASH_LINUX_CSRSS_SERVICE_V1" "$TMP/flash-linux-csrss.service" || fail "Csrss unit identity validation failed."

info "Installing FLASH performance engine..."
install -d -m 0755 "$APP_DIR"
install -m 0755 "$TMP/flash-performance-tuner.py" "$APP_DIR/flash-performance-tuner.py"
install -m 0755 "$TMP/flash-startup-manager.py" "$APP_DIR/flash-startup-manager.py"
ln -sfn "$APP_DIR/flash-startup-manager.py" "$STARTUP_MANAGER_BIN"
install -m 0755 "$TMP/flash-cachyos-scheduler.py" "$APP_DIR/flash-cachyos-scheduler.py"
ln -sfn "$APP_DIR/flash-cachyos-scheduler.py" "$CACHYOS_SCHEDULER_BIN"
install -m 0644 "$TMP/flash_vain_viewer_core.py" "$APP_DIR/flash_vain_viewer_core.py"
info "Installing unified Intel/AMD CPU Engine..."
install -d -m 0755 "$CPU_ENGINE_APP_DIR"
install -m 0755 "$TMP/flash_cpu_engine.py" "$CPU_ENGINE_APP_DIR/flash_cpu_engine.py"
ln -sfn "$CPU_ENGINE_APP_DIR/flash_cpu_engine.py" "$CPU_ENGINE_BIN"
install -m 0644 "$TMP/flash-performance-tuner.service" "$SERVICE"
ln -sfn "$APP_DIR/flash-performance-tuner.py" "$BIN"

info "Installing integrated hardware scheduler and Linux runtime..."
install -m 0755 "$TMP/flash-hardware-scheduler.py" "$SCHEDULER_BIN"
install -d -m 0755 "$RUNTIME_APP_DIR" /etc/systemd/system
install -m 0755 "$TMP/flash-linux-runtime.py" "$RUNTIME_APP_DIR/flash-linux-runtime.py"
install -m 0644 "$TMP/flash-linux-wininit.service" "$WININIT_SERVICE"
install -m 0644 "$TMP/flash-linux-csrss.service" "$CSRSS_SERVICE"
ln -sfn "$RUNTIME_APP_DIR/flash-linux-runtime.py" "$RUNTIME_BIN"
ln -sfn "$RUNTIME_APP_DIR/flash-linux-runtime.py" "$WININIT_BIN"
ln -sfn "$RUNTIME_APP_DIR/flash-linux-runtime.py" "$CSRSS_BIN"
ln -sfn "$RUNTIME_APP_DIR/flash-linux-runtime.py" "$SVCHOST_BIN"
if [[ ! -e "$SCHEDULER_SERVICE" ]] || grep -Fqx "# FLASH_HARDWARE_SCHEDULER_DWM_V1" "$SCHEDULER_SERVICE"; then
  install -d -m 0755 "$SCHEDULER_SERVICE_DIR"
  install -m 0644 "$TMP/flash-hardware-scheduler-dwm.service" "$SCHEDULER_SERVICE"
  systemctl --global enable flash-hardware-scheduler-dwm.service
else
  warn "Custom hardware scheduler DWM unit exists; it will be preserved and not enabled by FLASH."
fi
if [[ ! -e "$NOISE_SERVICE" ]] || grep -Fqx "# FLASH_HARDWARE_SCHEDULER_NOISE_V1" "$NOISE_SERVICE"; then
  install -d -m 0755 "$SCHEDULER_SERVICE_DIR"
  install -m 0644 "$TMP/flash-hardware-scheduler-noise.service" "$NOISE_SERVICE"
  systemctl --global enable flash-hardware-scheduler-noise.service
fi
install -d -m 0755 /etc/systemd/system
install -m 0644 "$TMP/flash-cachyos-scheduler.service" "$CACHYOS_SERVICE"
systemctl enable flash-cachyos-scheduler.service


if [[ ! -e "$AUDIO_SERVICE" ]] || grep -Fqx '# FLASH_AUDIO_LATENCY_TUNER_SERVICE_V1' "$AUDIO_SERVICE"; then
  install -d -m 0755 "$AUDIO_APP_DIR" "$AUDIO_SERVICE_DIR"
  install -m 0755 "$TMP/flash-audio-latency-tuner.py" "$AUDIO_APP_DIR/flash-audio-latency-tuner.py"
  install -m 0644 "$TMP/flash-audio-latency-tuner.service" "$AUDIO_SERVICE"
  ln -sfn "$AUDIO_APP_DIR/flash-audio-latency-tuner.py" "$AUDIO_BIN"
  systemctl --global enable flash-audio-latency-tuner.service
else
  warn "Custom audio latency unit preserved; FLASH audio service was not installed."
fi
if [[ ! -e "$PROCESS_SERVICE_FILE" ]] || grep -Fqx '# FLASH_PROCESS_DIRECTOR_SERVICE_V1' "$PROCESS_SERVICE_FILE"; then
  install -d -m 0755 "$PROCESS_SERVICE_DIR"
  install -m 0755 "$TMP/flash-process-director.py" "$APP_DIR/flash-process-director.py"
  install -m 0644 "$TMP/flash-process-director.service" "$PROCESS_SERVICE_FILE"
  ln -sfn "$APP_DIR/flash-process-director.py" "$PROCESS_BIN"
  if [[ ! -e "$MMCSS_BIN" && ! -L "$MMCSS_BIN" ]] ||
     { [[ -L "$MMCSS_BIN" ]] && [[ "$(readlink "$MMCSS_BIN")" == "$APP_DIR/flash-process-director.py" ]]; }; then
    ln -sfn "$APP_DIR/flash-process-director.py" "$MMCSS_BIN"
  fi
  systemctl --global enable "$PROCESS_SERVICE"
else
  warn "Custom process director unit preserved; FLASH process service was not installed."
fi

cat > /etc/default/flash-performance-tuner <<'EOF'
# FLASH tuner polling interval (seconds; accepted range 5..300).
FLASH_PERFORMANCE_INTERVAL=15

# Pin the minimum CPU performance request to the highest driver-reported point.
# svchost-style cgroup grouping split boundary: 3670016 KiB (3.5 GiB).
# At/below that threshold the FLASH units use flash-hosts-shared.slice.
# Hardware and firmware thermal/current/power protections remain authoritative.
FLASH_CPU_MAX_FREQUENCY_LOCK=1
EOF
chmod 0644 /etc/default/flash-performance-tuner

info "Starting the FLASH Linux boot coordinator; systemd provisions its state/runtime directories..."
systemctl daemon-reload
systemctl reset-failed flash-linux-wininit.service flash-linux-csrss.service >/dev/null 2>&1 || true
systemctl enable flash-linux-wininit.service
if ! systemctl restart flash-linux-wininit.service; then
  systemctl status flash-linux-wininit.service --no-pager -l >&2 || true
  journalctl -u flash-linux-wininit.service -n 80 --no-pager >&2 || true
  fail "FLASH Linux boot coordinator failed. Inspect with: journalctl -xeu flash-linux-wininit.service"
fi
systemctl enable flash-linux-csrss.service
if ! systemctl restart flash-linux-csrss.service; then
  systemctl status flash-linux-csrss.service --no-pager -l >&2 || true
  journalctl -u flash-linux-csrss.service -n 80 --no-pager >&2 || true
  fail "FLASH Linux session runtime failed. Inspect with: journalctl -xeu flash-linux-csrss.service"
fi
if ! systemctl start flash-cachyos-scheduler.service; then
  warn "Automatic CachyOS scheduler setup did not complete; the existing kernel scheduler remains in control. Inspect: journalctl -u flash-cachyos-scheduler.service"
fi

cat > "$PROFILE" <<'EOF'
# FLASH Adaptive Performance Tuner: thread hints for newly started login shells.
if [ -r /run/flash-performance-tuner/limits.env ]; then
    . /run/flash-performance-tuner/limits.env
fi
EOF
chmod 0644 "$PROFILE"

# Install the CLI utilities only when PipeWire itself is already installed.
# Installing pipewire-bin does not switch the user's active audio server.
if ! command -v pw-metadata >/dev/null 2>&1 || ! command -v pw-top >/dev/null 2>&1; then
  if dpkg-query -W -f='${db:Status-Status}' pipewire 2>/dev/null | grep -qx installed; then
    if command -v apt-get >/dev/null 2>&1; then
      info "Installing pipewire-bin CLI utilities required for live latency telemetry..."
      DEBIAN_FRONTEND=noninteractive apt-get -o "DPkg::Lock::Timeout=600" install -y --no-install-recommends pipewire-bin ||
        warn "Could not install pipewire-bin; audio tuning will remain inactive until the utilities are available."
    fi
  fi
fi

if (( RESPECT_POWER_MANAGERS )); then
  info "Skipping takeover; external CPU power managers remain untouched. FLASH will defer CPUFreq/EPP writes while another manager is active."
else
  info "Taking exclusive CPU power-policy ownership..."
  if python3 "$APP_DIR/flash-performance-tuner.py" takeover; then
    info "Competing CPU power managers are stopped and masked; FLASH will own the exposed CPUFreq policy."
  else
    warn "Power-manager takeover was incomplete. Inspect the saved state with: sudo flash-performance-tuner status"
  fi
fi

info "Enabling and starting the system service..."
was_active=0
if systemctl is-active --quiet flash-performance-tuner.service; then
  was_active=1
fi
systemctl daemon-reload
systemctl enable --now flash-performance-tuner.service
if (( was_active )); then
  info "Restarting the existing service to load the updated tuner..."
  systemctl restart flash-performance-tuner.service
fi
if [[ -n "${SUDO_USER:-}" ]] && id "$SUDO_USER" >/dev/null 2>&1; then
  PROCESS_HOME="$(getent passwd "$SUDO_USER" | cut -d: -f6)"
  runuser -u "$SUDO_USER" -- env HOME="$PROCESS_HOME" \
    python3 "$APP_DIR/flash-process-director.py" init ||
    warn "Could not initialize process-rules.json; create it with: flash-process-director init"
  runuser -u "$SUDO_USER" -- install -d -m 0700 \
    "$PROCESS_HOME/.local/state/flash-process-director" ||
    warn "Could not initialize the Process Director state directory; inspect its ownership and permissions."
fi

if [[ -n "${SUDO_USER:-}" ]] && id "$SUDO_USER" >/dev/null 2>&1; then
  PROCESS_UID="$(id -u "$SUDO_USER")"
  PROCESS_HOME="$(getent passwd "$SUDO_USER" | cut -d: -f6)"
  if [[ -S "/run/user/$PROCESS_UID/bus" ]]; then
    runuser -u "$SUDO_USER" -- env \
      HOME="$PROCESS_HOME" \
      XDG_RUNTIME_DIR="/run/user/$PROCESS_UID" \
      DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$PROCESS_UID/bus" \
      systemctl --user daemon-reload || true

    if [[ -f "$NOISE_SERVICE" ]] && grep -Fqx "# FLASH_HARDWARE_SCHEDULER_NOISE_V1" "$NOISE_SERVICE"; then
      if runuser -u "$SUDO_USER" -- env HOME="$PROCESS_HOME" \
        XDG_RUNTIME_DIR="/run/user/$PROCESS_UID" \
        DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$PROCESS_UID/bus" \
        systemctl --user enable --now flash-hardware-scheduler-noise.service; then
        info "Adaptive timer-slack manager enabled for the active desktop session; unsupported Wayland/no-EWMH sessions remain observe-only."
      else
        warn "Scheduler-noise user service is globally enabled but did not start in this session."
      fi
    fi

    if [[ -f "$SCHEDULER_SERVICE" ]] && grep -Fqx "# FLASH_HARDWARE_SCHEDULER_DWM_V1" "$SCHEDULER_SERVICE"; then
      runuser -u "$SUDO_USER" -- env HOME="$PROCESS_HOME" \
        XDG_RUNTIME_DIR="/run/user/$PROCESS_UID" \
        DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$PROCESS_UID/bus" \
        systemctl --user enable --now flash-hardware-scheduler-dwm.service ||
        warn "Hardware scheduler DWM watcher is enabled globally but did not start in this session."
    fi

    if [[ -f "$AUDIO_SERVICE" ]] && grep -Fqx '# FLASH_AUDIO_LATENCY_TUNER_SERVICE_V1' "$AUDIO_SERVICE"; then
      if runuser -u "$SUDO_USER" -- env \
        HOME="$PROCESS_HOME" \
        XDG_RUNTIME_DIR="/run/user/$PROCESS_UID" \
        DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$PROCESS_UID/bus" \
        systemctl --user enable --now flash-audio-latency-tuner.service; then
        info "Audio latency user service enabled in the active desktop session."
      else
        warn "Audio latency service is globally enabled; inspect the user's systemd manager if it did not start."
      fi
    fi

    if [[ -x "$PROCESS_BIN" ]] && [[ -f "$PROCESS_SERVICE_FILE" ]] && grep -Fqx '# FLASH_PROCESS_DIRECTOR_SERVICE_V1' "$PROCESS_SERVICE_FILE"; then
      if runuser -u "$SUDO_USER" -- env \
        HOME="$PROCESS_HOME" \
        XDG_RUNTIME_DIR="/run/user/$PROCESS_UID" \
        DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$PROCESS_UID/bus" \
        systemctl --user enable --now "$PROCESS_SERVICE"; then
        info "Process Director user service enabled; rules file: $PROCESS_HOME/.config/flash-performance-tuner/process-rules.json"
      else
        warn "Process Director is globally enabled; inspect the user's systemd manager if it did not start."
      fi
    fi
  else
    info "Per-user audio, Process Director and scheduler-noise services are globally enabled and will start at the user's next login."
  fi
fi

sleep 1
service_user="$(systemctl show -p User --value flash-performance-tuner.service)"
[[ "$service_user" == "root" ]] || fail "FLASH service is not configured to run with root privileges."
systemctl is-enabled --quiet flash-performance-tuner.service ||
  fail "FLASH CPU service is not enabled for automatic boot startup."
if systemctl is-active --quiet flash-performance-tuner.service; then
  info "Root background service is active and enabled at boot."
else
  warn "Service did not report active. Inspect: sudo journalctl -u flash-performance-tuner -n 80 --no-pager"
  exit 1
fi

info "Installation complete."
printf '\n'
printf 'Hardware: sudo flash-performance-tuner hardware\n'
printf 'Integrated hardware scheduler: flash-performance-tuner scheduler hardware\n'
printf 'Windows 11 QoS status: flash-performance-tuner windows11 status\n'
printf 'Windows 11 QoS game plan: flash-performance-tuner windows11 plan --role game\n'
printf 'Windows 11 QoS launch: flash-performance-tuner windows11 run --role game -- steam\n'
printf 'Windows 11 QoS multimedia: flash-performance-tuner windows11 run --role multimedia -- ardour\n'
printf 'Unified CPU Engine: flash-performance-tuner cpu-engine detect\n'
printf 'CPU Turbo: sudo flash-performance-tuner cpu-engine turbo enable|disable\n'
printf 'MMCSS-inspired process tuning: flash-performance-tuner mmcss status|enable|apply|restore\n'
printf 'MMCSS service alias: systemctl --user status flash-mmcssd.service\n'
printf 'CachyOS scheduler status/auto: sudo flash-performance-tuner cachyos status / auto\n'
printf 'CachyOS scheduler switch: sudo flash-performance-tuner cachyos switch --sched lavd --profile gaming\n'
printf 'CachyOS BORE status: sudo flash-performance-tuner cachyos bore status\n'
printf 'Scheduler-noise status/scan: flash-performance-tuner scheduler noise status / scan\n'
printf 'Scheduler-noise restore: flash-performance-tuner scheduler noise restore\n'
printf 'Startup plan/apply: flash-performance-tuner startup plan --profile gaming / apply --profile gaming\n'
printf 'Startup restore: flash-performance-tuner startup restore\n'
printf 'System/idle/IRQ view: flash-performance-tuner scheduler system status\n'
printf 'Wininit compatibility role: flash-wininit status\n'
printf 'CSRSS-compatible sessions: flash-csrss sessions\n'
printf 'SVCHOST-compatible split policy: flash-svchost status\n'
printf 'Combined runtime view: flash-performance-tuner runtime svchost status\n'
printf 'Status:   sudo flash-performance-tuner status\n'
printf 'Process view: sudo flash-performance-tuner processes\n'
printf 'IRQ plan: sudo flash-performance-tuner irq-plan\n'
printf 'Apply IRQ profile: sudo flash-performance-tuner irq-apply --profile latency\n'
printf 'Audio status: flash-audio-latency-tuner status\n'
printf 'Audio logs: journalctl --user -u flash-audio-latency-tuner -f\n'
printf 'Process rules: flash-process-director status\n'
printf 'Edit rules: ~/.config/flash-performance-tuner/process-rules.json\n'
printf 'Process logs: journalctl --user -u flash-process-director -f\n'
printf 'Logs:     sudo journalctl -u flash-performance-tuner -f\n'
printf 'Stop:     sudo systemctl disable --now flash-performance-tuner\n'
printf 'Remove:    curl -fsSL --retry 3 %s/flash-performance-tuner-uninstall.sh -o /tmp/flash-performance-tuner-uninstall.sh && sudo bash /tmp/flash-performance-tuner-uninstall.sh\n' "$REPO"
