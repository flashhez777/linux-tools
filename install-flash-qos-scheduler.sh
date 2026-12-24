#!/usr/bin/env bash
# FLASH_QOS_SCHEDULER_INSTALLER_V1
set -Eeuo pipefail

readonly RAW_BASE="https://raw.githubusercontent.com/flashhez777/linux-tools/main"
readonly SCRIPT_URL="$RAW_BASE/flash-qos-scheduler.py"
readonly UNIT_URL="$RAW_BASE/systemd/flash-qos-scheduler.service"
readonly APP_PATH="/usr/local/sbin/flash-qos-scheduler"
readonly UNIT_PATH="/etc/systemd/system/flash-qos-scheduler.service"
readonly CONFIG_PATH="/etc/default/flash-qos-scheduler"
readonly MODULES_FILE="/etc/modules-load.d/flash-qos-scheduler.conf"
TMP_DIR=""

log(){ printf '[FLASH][QOS][INFO] %s\n' "$*"; }
warn(){ printf '[FLASH][QOS][WARN] %s\n' "$*" >&2; }
fail(){ printf '[FLASH][QOS][ERROR] %s\n' "$*" >&2; exit 1; }
cleanup(){ [[ -z "$TMP_DIR" || ! -d "$TMP_DIR" ]] || rm -rf -- "$TMP_DIR"; }
trap cleanup EXIT

usage(){
  cat <<'USAGE'
FLASH // Autonomous Network QoS Scheduler

Install and enable the offline system service:
  curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-qos-scheduler.sh | sudo bash

After installation:
  sudo flash-qos-scheduler status
  sudo journalctl -u flash-qos-scheduler -f

Optional bandwidth configuration:
  sudoedit /etc/default/flash-qos-scheduler
  sudo systemctl restart flash-qos-scheduler

Uninstall:
  curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-qos-scheduler-uninstall.sh | sudo bash

Download shaping automatically attempts CAKE autorate-ingress when the interface has no existing ingress/clsact manager.
The local policy engine is offline and does not use Ollama, hosted LLMs, or APIs.
USAGE
}

if [[ "$(id -u)" != "0" ]]; then
  fail "Run with sudo: curl ... | sudo bash"
fi
[[ -r /etc/os-release ]] || fail "Cannot identify this operating system."
# shellcheck disable=SC1091
. /etc/os-release
case " ${ID:-} ${ID_LIKE:-} " in
  *kali*|*debian*|*ubuntu*) ;;
  *) fail "Kali Linux and Debian/Ubuntu-family systems are supported. Detected: ${PRETTY_NAME:-unknown}." ;;
esac
command -v systemctl >/dev/null 2>&1 || fail "systemd is required."
command -v python3 >/dev/null 2>&1 || fail "Python 3 is required."
command -v curl >/dev/null 2>&1 || fail "curl is required. Install curl and rerun."
if ! command -v tc >/dev/null 2>&1 || ! command -v ip >/dev/null 2>&1; then
  command -v apt-get >/dev/null 2>&1 || fail "iproute2 is missing and apt-get is unavailable."
  log "Installing iproute2..."
  apt-get update
  DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends iproute2
fi

if [[ -L "$APP_PATH" ]]; then
  fail "Existing $APP_PATH is a symbolic link; refusing to replace it."
fi
if [[ -e "$APP_PATH" ]] && ! grep -Fq 'FLASH_QOS_SCHEDULER_V1' "$APP_PATH"; then
  fail "Existing $APP_PATH is not FLASH-owned; refusing to replace it."
fi
if [[ -e "$UNIT_PATH" ]] &&
   ! grep -Fqx '# FLASH_QOS_SCHEDULER_SERVICE_V1' "$UNIT_PATH"; then
  fail "Existing $UNIT_PATH is not FLASH-owned; refusing to replace it."
fi

TMP_DIR="$(mktemp -d /tmp/flash-qos.XXXXXX)"
log "Downloading scheduler and service unit over HTTPS..."
curl --fail --location --silent --show-error --retry 3 --connect-timeout 15 --max-time 180 \
  --proto '=https' --tlsv1.2 "$SCRIPT_URL" -o "$TMP_DIR/flash-qos-scheduler.py"
curl --fail --location --silent --show-error --retry 3 --connect-timeout 15 --max-time 180 \
  --proto '=https' --tlsv1.2 "$UNIT_URL" -o "$TMP_DIR/flash-qos-scheduler.service"

[[ -s "$TMP_DIR/flash-qos-scheduler.py" ]] || fail "Downloaded scheduler is empty."
[[ -s "$TMP_DIR/flash-qos-scheduler.service" ]] || fail "Downloaded systemd unit is empty."
grep -Fq 'FLASH_QOS_SCHEDULER_V1' "$TMP_DIR/flash-qos-scheduler.py" || fail "Scheduler identity check failed."
grep -Fqx '# FLASH_QOS_SCHEDULER_SERVICE_V1' "$TMP_DIR/flash-qos-scheduler.service" || fail "Service unit identity check failed."
python3 -m py_compile "$TMP_DIR/flash-qos-scheduler.py" || fail "Scheduler Python syntax validation failed."
python3 "$TMP_DIR/flash-qos-scheduler.py" --help >/dev/null || fail "Scheduler CLI validation failed."
systemd-analyze verify "$TMP_DIR/flash-qos-scheduler.service" || fail "systemd unit validation failed."

install -D -o root -g root -m 0755 "$TMP_DIR/flash-qos-scheduler.py" "$APP_PATH"
install -D -o root -g root -m 0644 "$TMP_DIR/flash-qos-scheduler.service" "$UNIT_PATH"
if [[ -L "$CONFIG_PATH" ]]; then
  fail "Existing $CONFIG_PATH is a symbolic link; refusing to read or replace it."
fi
if [[ ! -e "$CONFIG_PATH" ]]; then
  install -d -o root -g root -m 0755 /etc/default
  cat > "$CONFIG_PATH" <<'CONFIG'
# FLASH Autonomous Network QoS Scheduler
# 0 means no fixed rate limit. CAKE still provides per-flow queue management.
FLASH_QOS_UPLOAD_KBIT=0

# Download shaping is attempted automatically with CAKE autorate-ingress.
# Set ENABLE_DOWNLOAD=0 to disable; a positive DOWNLOAD_KBIT selects fixed rate.
FLASH_QOS_DOWNLOAD_KBIT=0
FLASH_QOS_ENABLE_DOWNLOAD=1

# Telemetry sampling and latency probe cadence.
FLASH_QOS_POLL_INTERVAL=5
FLASH_QOS_PROBE_INTERVAL=15
FLASH_QOS_PROBE_HOST=1.1.1.1
CONFIG
  chmod 0644 "$CONFIG_PATH"
fi

# Load optional qdisc modules during installation, then persist only modules
# that the running kernel actually provides. The daemon has no CAP_SYS_MODULE.
MODULES=()
if command -v modprobe >/dev/null 2>&1; then
  if modprobe sch_cake 2>/dev/null; then
    MODULES+=("sch_cake")
  else
    warn "sch_cake is unavailable; fq_codel will be used where safe."
  fi
  if modprobe ifb 2>/dev/null; then
    MODULES+=("ifb")
  else
    warn "ifb is unavailable; optional download shaping will remain inactive."
  fi
fi
if [[ -L "$MODULES_FILE" ]]; then
  fail "Existing $MODULES_FILE is a symbolic link; refusing to replace it."
elif [[ -e "$MODULES_FILE" ]] && ! grep -Fqx '# FLASH_QOS_MODULES_LOAD_V1' "$MODULES_FILE"; then
  warn "Existing kernel module-load configuration is not FLASH-owned; preserving it."
elif (("${#MODULES[@]}" > 0)); then
  {
    printf '%s\n' '# FLASH_QOS_MODULES_LOAD_V1'
    printf '%s\n' "${MODULES[@]}"
  } > "$TMP_DIR/flash-qos-modules.conf"
  install -D -o root -g root -m 0644 "$TMP_DIR/flash-qos-modules.conf" "$MODULES_FILE"
elif [[ -e "$MODULES_FILE" ]]; then
  rm -f -- "$MODULES_FILE"
fi

systemctl daemon-reload
systemctl enable --now flash-qos-scheduler.service
systemctl is-active --quiet flash-qos-scheduler.service || {
  systemctl --no-pager --full status flash-qos-scheduler.service >&2 || true
  fail "Service did not reach active state. Inspect journalctl -u flash-qos-scheduler."
}
log "Installed and enabled flash-qos-scheduler.service."
log "Check status with: sudo flash-qos-scheduler status"
log "Download shaping will use CAKE autorate-ingress when the interface passes ownership checks."
