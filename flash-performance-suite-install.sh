#!/usr/bin/env bash
# FLASH // Unified Adaptive CPU, Swap, Intel Performance and ThinkPad Power Setup
# FLASH_PERFORMANCE_SUITE_INSTALLER_V2
# Run as the normal desktop user. The script requests sudo only when required.
set -Eeuo pipefail

RAW="https://raw.githubusercontent.com/flashhez777/linux-tools/main"
TMP="$(mktemp -d)"
trap 'rm -rf -- "$TMP"' EXIT

info(){ printf '[FLASH][SUITE][INFO] %s\n' "$*"; }
warn(){ printf '[FLASH][SUITE][WARN] %s\n' "$*" >&2; }
fail(){ printf '[FLASH][SUITE][ERROR] %s\n' "$*" >&2; exit 1; }


RESPECT_POWER_MANAGERS=0
SKIP_THINKPAD_BATTERY=0
while (($#)); do
  case "$1" in
    --respect-power-managers) RESPECT_POWER_MANAGERS=1 ;;
    --skip-thinkpad-battery) SKIP_THINKPAD_BATTERY=1 ;;
    --help|-h)
      cat <<'USAGE'
FLASH Unified Performance Suite

  bash flash-performance-suite-install.sh
  bash flash-performance-suite-install.sh --respect-power-managers --skip-thinkpad-battery

--respect-power-managers leaves TLP, power-profiles-daemon, auto-cpufreq,
tuned and other existing CPU power managers enabled. FLASH defers CPUFreq/EPP
writes while another manager owns that policy.
--skip-thinkpad-battery skips the optional ThinkPad charge-threshold policy.
USAGE
      exit 0
      ;;
    *) fail "Unknown option: $1" ;;
  esac
  shift
done
[[ $EUID -ne 0 ]] || fail "Run as your normal desktop user, not with sudo. The installer will request sudo when needed."
[[ -r /etc/os-release ]] || fail "Cannot identify this operating system."
# shellcheck disable=SC1091
. /etc/os-release
case " ${ID:-} ${ID_LIKE:-} " in
  *kali*|*debian*) ;;
  *) fail "Kali Linux and Debian-family systems are supported. Detected: ${PRETTY_NAME:-unknown}." ;;
esac
command -v systemctl >/dev/null 2>&1 || fail "systemd is required."
command -v python3 >/dev/null 2>&1 || fail "Python 3 is required."
if ! command -v curl >/dev/null 2>&1 && ! command -v wget >/dev/null 2>&1; then
  fail "Install curl or wget first; one is required to download FLASH components."
fi

fetch_file() {
  local url="$1" destination="$2"
  if command -v curl >/dev/null 2>&1; then
    curl --fail --location --silent --show-error --retry 3 \
      --retry-delay 2 --connect-timeout 15 --max-time 180 \
      --proto '=https' --tlsv1.2 "$url" --output "$destination"
  else
    wget --https-only --tries=3 --timeout=30 --output-document="$destination" "$url"
  fi
}

info "Downloading all relevant FLASH power/performance installers..."
fetch_file "$RAW/flash-performance-tuner.py" "$TMP/flash-performance-tuner.py"
fetch_file "$RAW/flash-performance-tuner-install.sh" "$TMP/flash-performance-tuner-install.sh"
fetch_file "$RAW/systemd/flash-performance-tuner.service" "$TMP/flash-performance-tuner.service"
fetch_file "$RAW/flash-intel-color.sh" "$TMP/flash-intel-color.sh"
fetch_file "$RAW/thinkpad-battery-manager.sh" "$TMP/thinkpad-battery-manager.sh"

[[ -s "$TMP/flash-performance-tuner.py" ]] || fail "Adaptive performance engine download is empty."
[[ -s "$TMP/flash-performance-tuner-install.sh" ]] || fail "Adaptive performance installer download is empty."
[[ -s "$TMP/flash-intel-color.sh" ]] || fail "Intel control-center installer download is empty."
[[ -s "$TMP/thinkpad-battery-manager.sh" ]] || fail "ThinkPad power manager download is empty."

grep -Fq 'FLASH Adaptive CPU and Memory Performance Tuner' "$TMP/flash-performance-tuner.service" || fail "systemd unit identity validation failed."
grep -Fq 'FLASH Adaptive Performance Tuner' "$TMP/flash-performance-tuner.py" || grep -Fq 'FLASH adaptive performance tuner' "$TMP/flash-performance-tuner.py" || fail "Adaptive engine identity validation failed."
grep -Fq 'FLASH Intel Color Tuner' "$TMP/flash-intel-color.sh" || fail "Intel control-center installer identity validation failed."
grep -Fq 'FLASH_THINKPAD_BATTERY_MANAGER_V1' "$TMP/thinkpad-battery-manager.sh" || fail "ThinkPad power-manager identity validation failed."

info "Validating downloaded shell and Python files..."
bash -n "$TMP/flash-performance-tuner-install.sh" || fail "Adaptive performance installer failed Bash syntax validation."
bash -n "$TMP/flash-intel-color.sh" || fail "Intel control-center installer failed Bash syntax validation."
bash -n "$TMP/thinkpad-battery-manager.sh" || fail "ThinkPad power-manager installer failed Bash syntax validation."
python3 -m py_compile "$TMP/flash-performance-tuner.py" || fail "Adaptive performance engine failed Python syntax validation."
rm -rf -- "$TMP/__pycache__"

info "Requesting administrator authorization once..."
sudo -v

info "Installing the adaptive CPU governor, EPP, RAM/thread and swap controller..."
if (( RESPECT_POWER_MANAGERS )); then
  sudo bash "$TMP/flash-performance-tuner-install.sh" --respect-power-managers
else
  sudo bash "$TMP/flash-performance-tuner-install.sh"
fi

# Detect any supported PCI display controller. The FLASH Graphics Control
# Center is cross-vendor: Intel i915/Xe, AMD amdgpu and NVIDIA driver controls
# are shown only when the active driver actually exposes them.
DISPLAY_GPU=0
GPU_VENDORS=()
for vendor_path in /sys/bus/pci/devices/*/vendor; do
  [[ -r "$vendor_path" ]] || continue
  vendor="$(cat "$vendor_path" 2>/dev/null || true)"
  case "$vendor" in
    0x8086) vendor_name="Intel" ;;
    0x1002) vendor_name="AMD" ;;
    0x10de) vendor_name="NVIDIA" ;;
    *) continue ;;
  esac
  device_dir="${vendor_path%/vendor}"
  class="$(cat "$device_dir/class" 2>/dev/null || true)"
  if [[ "$class" == 0x03* ]]; then
    DISPLAY_GPU=1
    [[ " ${GPU_VENDORS[*]:-} " == *" $vendor_name "* ]] || GPU_VENDORS+=("$vendor_name")
  fi
done

if (( DISPLAY_GPU )); then
  info "Supported display controller(s) detected: ${GPU_VENDORS[*]}. Installing FLASH Graphics Control Center..."
  # Run as the desktop user: UI, launchers and profiles belong in that user's home.
  # System dependencies and the fixed privileged helper request sudo as required.
  if ! bash "$TMP/flash-intel-color.sh" install; then
    fail "Graphics Control Center installation failed. The adaptive CPU/RAM service is installed; inspect the graphics installer output and rerun this suite installer."
  fi
  # The root restore unit applies saved, explicitly accepted Intel GT/backlight
  # settings at boot. It does not invent an overclock or GPU power limit.
  bash "$TMP/flash-intel-color.sh" autostart enable ||
    warn "Graphics Control Center was installed, but its saved hardware restore could not be enabled."
else
  info "No supported Intel/AMD/NVIDIA PCI display controller detected. Skipping the graphics UI; CPU/RAM service remains enabled."
fi

# ThinkPad battery thresholds and TLP are installed only on supported ThinkPads.
DMI_VENDOR="$(cat /sys/class/dmi/id/sys_vendor 2>/dev/null || true)"
DMI_PRODUCT="$(cat /sys/class/dmi/id/product_name 2>/dev/null || true)"
IS_THINKPAD=0
THINKPAD_STATUS="skipped (not a ThinkPad)"
if [[ "$DMI_PRODUCT" == *ThinkPad* ]] && [[ "$DMI_VENDOR" == *Lenovo* || "$DMI_VENDOR" == *IBM* ]]; then
  IS_THINKPAD=1
  THINKPAD_STATUS="skipped (no supported battery charge controls)"
fi

if (( IS_THINKPAD )) && (( SKIP_THINKPAD_BATTERY )); then
  THINKPAD_STATUS="skipped by request"
  info "ThinkPad battery policy skipped by request; existing charge thresholds and TLP state are untouched."
elif (( IS_THINKPAD )); then
  info "ThinkPad hardware detected. Checking native battery charge-threshold support..."
  sudo modprobe thinkpad_acpi || true
  shopt -s nullglob
  SUPPORTED_BATTERY=0
  for battery_dir in /sys/class/power_supply/BAT0 /sys/class/power_supply/BAT1; do
    if [[ -e "$battery_dir/charge_control_start_threshold" && -e "$battery_dir/charge_control_end_threshold" ]]; then
      SUPPORTED_BATTERY=1
      break
    fi
  done

  if (( SUPPORTED_BATTERY )); then
    CONFLICTS=()
    for service in \
      power-profiles-daemon.service \
      auto-cpufreq.service \
      tuned.service \
      intel-lpmd.service \
      laptop-mode.service \
      system76-power.service; do
      if systemctl is-active --quiet "$service" 2>/dev/null; then
        CONFLICTS+=("$service")
      fi
    done

    if (("${#CONFLICTS[@]}" > 0)); then
      THINKPAD_STATUS="skipped (conflicting manager: ${CONFLICTS[*]})"
      warn "ThinkPad/TLP auto-setup skipped because competing power managers are active: ${CONFLICTS[*]}."
      warn "The adaptive service will respect the active manager and continue RAM, swap and telemetry work."
    else
      info "Supported ThinkPad battery controls found. Installing TLP battery policy (85% start / 88% stop) and boot/resume automation..."
      # Use the staged, validated source rather than downloading a second copy.
      if ! sudo bash "$TMP/thinkpad-battery-manager.sh" --root-install; then
        fail "ThinkPad/TLP setup failed. The adaptive service remains installed; review the battery-manager output."
      fi
      THINKPAD_STATUS="installed (85% start / 88% stop)"
    fi
  else
    warn "ThinkPad detected, but the kernel did not expose both charge-threshold controls. TLP battery policy was not installed."
  fi
fi

if ! sudo systemctl is-enabled --quiet flash-performance-tuner.service; then
  fail "FLASH performance service was not enabled."
fi
if ! sudo systemctl is-active --quiet flash-performance-tuner.service; then
  fail "FLASH performance service is not active. Inspect: sudo journalctl -u flash-performance-tuner -n 100 --no-pager"
fi

printf '\n'
printf '============================================================\n'
printf ' FLASH // UNIFIED PERFORMANCE SUITE\n'
printf '============================================================\n'
printf 'Adaptive CPU / EPP / RAM / swap : installed and enabled\n'
printf 'Graphics Control Center         : %s\n' "$([[ $DISPLAY_GPU -eq 1 ]] && printf 'installed (%s)' "${GPU_VENDORS[*]}" || printf 'skipped (no supported display GPU)')"
printf 'ThinkPad TLP battery manager    : %s\n' "$THINKPAD_STATUS"
printf '\n'
printf 'Hardware report : sudo flash-performance-tuner status\n'
printf 'Service status  : sudo systemctl status flash-performance-tuner\n'
printf 'Live logs       : sudo journalctl -u flash-performance-tuner -f\n'
if (( DISPLAY_GPU )); then
  printf 'Graphics UI     : launch FLASH Graphics Control Center from the application menu\n'
fi
if (( RESPECT_POWER_MANAGERS )); then
  printf 'Power managers  : existing TLP/PPD/auto-cpufreq/tuned services preserved\n'
fi
printf '\n'
printf 'The CPU policy owner is selected safely: FLASH CPUFreq, TLP, or an active\n'
printf 'power manager. FLASH continues RAM/thread and swap monitoring where compatible.\n'
