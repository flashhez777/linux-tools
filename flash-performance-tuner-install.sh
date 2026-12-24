#!/usr/bin/env bash
# FLASH_PERFORMANCE_TUNER_INSTALLER_V1
set -Eeuo pipefail

REPO="https://raw.githubusercontent.com/flashhez777/linux-tools/main"
APP_DIR="/usr/local/lib/flash-performance-tuner"
BIN="/usr/local/bin/flash-performance-tuner"
SERVICE="/etc/systemd/system/flash-performance-tuner.service"
PROFILE="/etc/profile.d/flash-performance-tuner.sh"
AUDIO_APP_DIR="/usr/local/lib/flash-audio-latency-tuner"
AUDIO_BIN="/usr/local/bin/flash-audio-latency-tuner"
AUDIO_SERVICE_DIR="/etc/systemd/user"
AUDIO_SERVICE="$AUDIO_SERVICE_DIR/flash-audio-latency-tuner.service"
PROCESS_BIN="/usr/local/bin/flash-process-director"
PROCESS_SERVICE="flash-process-director.service"
PROCESS_SERVICE_DIR="/etc/systemd/user"
PROCESS_SERVICE_FILE="$PROCESS_SERVICE_DIR/$PROCESS_SERVICE"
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

if [[ "${1:-}" == "--uninstall" ]]; then
  info "Stopping and restoring FLASH performance settings..."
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
      # Restore the user's saved per-thread affinity/nice values even when
      # no graphical session bus is available.
      if [[ -x "$APP_DIR/flash-process-director.py" ]]; then
        runuser -u "$SUDO_USER" -- env HOME="$PROCESS_HOME" \
          python3 "$APP_DIR/flash-process-director.py" restore >/dev/null 2>&1 || true
      fi
    fi
    rm -f -- "$PROCESS_SERVICE_FILE" "$PROCESS_BIN"
  fi
  systemctl disable --now flash-performance-tuner.service >/dev/null 2>&1 || true
  if [[ -x "$APP_DIR/flash-performance-tuner.py" ]]; then
    python3 "$APP_DIR/flash-performance-tuner.py" restore || true
    python3 "$APP_DIR/flash-performance-tuner.py" release-takeover ||
      fail "Could not restore the original power-manager states; preserving FLASH recovery data."
  fi
  rm -f -- "$BIN" "$SERVICE" "$PROFILE" /etc/default/flash-performance-tuner
  rm -rf -- "$APP_DIR" /var/lib/flash-performance-tuner /run/flash-performance-tuner
  systemctl daemon-reload
  info "FLASH Adaptive Performance Tuner removed."
  exit 0
fi

if command -v curl >/dev/null 2>&1; then
  FETCH=(curl -fsSL --retry 3 --connect-timeout 15 --max-time 180)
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
"${FETCH[@]}" "$REPO/flash-performance-tuner.py" > "$TMP/flash-performance-tuner.py"
"${FETCH[@]}" "$REPO/systemd/flash-performance-tuner.service" > "$TMP/flash-performance-tuner.service"
"${FETCH[@]}" "$REPO/flash-audio-latency-tuner.py" > "$TMP/flash-audio-latency-tuner.py"
"${FETCH[@]}" "$REPO/systemd/user/flash-audio-latency-tuner.service" > "$TMP/flash-audio-latency-tuner.service"
"${FETCH[@]}" "$REPO/flash-process-director.py" > "$TMP/flash-process-director.py"
"${FETCH[@]}" "$REPO/systemd/user/flash-process-director.service" > "$TMP/flash-process-director.service"
"${FETCH[@]}" "$REPO/flash_vain_viewer_core.py" > "$TMP/flash_vain_viewer_core.py"
[[ -s "$TMP/flash-performance-tuner.py" ]] || fail "Performance engine download is empty."
[[ -s "$TMP/flash-performance-tuner.service" ]] || fail "systemd unit download is empty."
[[ -s "$TMP/flash-audio-latency-tuner.py" ]] || fail "Audio latency engine download is empty."
[[ -s "$TMP/flash-audio-latency-tuner.service" ]] || fail "Audio latency user service download is empty."
[[ -s "$TMP/flash-process-director.py" ]] || fail "Process director engine download is empty."
[[ -s "$TMP/flash-process-director.service" ]] || fail "Process director user service download is empty."
[[ -s "$TMP/flash_vain_viewer_core.py" ]] || fail "VAIN hardware viewer core download is empty."
python3 -m py_compile "$TMP/flash-performance-tuner.py" "$TMP/flash-audio-latency-tuner.py" "$TMP/flash-process-director.py" "$TMP/flash_vain_viewer_core.py" || fail "Python syntax validation failed."
grep -q "FLASH Adaptive CPU and Memory Performance Tuner" "$TMP/flash-performance-tuner.service" || fail "systemd unit identity check failed."
grep -Fq '# FLASH_AUDIO_LATENCY_TUNER_V1' "$TMP/flash-audio-latency-tuner.py" || fail "Audio engine identity check failed."
grep -Fq '# FLASH_AUDIO_LATENCY_TUNER_SERVICE_V1' "$TMP/flash-audio-latency-tuner.service" || fail "Audio user service identity check failed."
grep -Fq '# FLASH_PROCESS_DIRECTOR_V1' "$TMP/flash-process-director.py" || fail "Process director identity check failed."
grep -Fq '# FLASH_PROCESS_DIRECTOR_SERVICE_V1' "$TMP/flash-process-director.service" || fail "Process director user service identity check failed."
grep -Fq 'def identify_cpu_platform' "$TMP/flash_vain_viewer_core.py" || fail "VAIN hardware viewer core validation failed."

info "Installing FLASH performance engine..."
install -d -m 0755 "$APP_DIR"
install -m 0755 "$TMP/flash-performance-tuner.py" "$APP_DIR/flash-performance-tuner.py"
install -m 0644 "$TMP/flash_vain_viewer_core.py" "$APP_DIR/flash_vain_viewer_core.py"
install -m 0644 "$TMP/flash-performance-tuner.service" "$SERVICE"
ln -sfn "$APP_DIR/flash-performance-tuner.py" "$BIN"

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
  systemctl --global enable "$PROCESS_SERVICE"
else
  warn "Custom process director unit preserved; FLASH process service was not installed."
fi

cat > /etc/default/flash-performance-tuner <<'EOF'
# FLASH tuner polling interval (seconds; accepted range 5..300).
FLASH_PERFORMANCE_INTERVAL=15
EOF
chmod 0644 /etc/default/flash-performance-tuner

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

info "Taking exclusive CPU power-policy ownership..."
if python3 "$APP_DIR/flash-performance-tuner.py" takeover; then
  info "Competing CPU power managers are stopped and masked; FLASH will own the exposed CPUFreq policy."
else
  warn "Power-manager takeover was incomplete. Inspect the saved state with: sudo flash-performance-tuner status"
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
    info "Per-user audio latency and Process Director services are globally enabled and will start at the user's next login."
  fi
fi

sleep 1
if systemctl is-active --quiet flash-performance-tuner.service; then
  info "Service is active."
else
  warn "Service did not report active. Inspect: sudo journalctl -u flash-performance-tuner -n 80 --no-pager"
  exit 1
fi

info "Installation complete."
printf '\n'
printf 'Hardware: sudo flash-performance-tuner hardware\n'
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
printf 'Uninstall: curl -fsSL %s/flash-performance-tuner-install.sh -o /tmp/flash-performance-tuner-install.sh && sudo bash /tmp/flash-performance-tuner-install.sh --uninstall\n' "$REPO"
