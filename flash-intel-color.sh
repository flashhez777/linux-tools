#!/usr/bin/env bash
# FLASH Intel Color Tuner
# FLASH_INTEL_COLOR_LAUNCHER_V1
# FLASH_INTEL_COLOR_LAUNCHER_V2
# X11: set the CRTC gamma LUT through RandR (the X server owns DRM master).
# KMS: set the legacy DRM CRTC gamma LUT directly through libdrm ioctls.
# This does not write GPU firmware, overclock, voltage, or kernel parameters.
set -Eeuo pipefail

APP="flash-intel-color"
CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/$APP"
CONFIG_FILE="$CONFIG_DIR/settings.conf"
DISPLAY_CONFIG="$CONFIG_DIR/display.conf"
DISPLAY_MODE_CONFIG_DIR="$CONFIG_DIR/display-modes"
BIN_DIR="${HOME}/.local/bin"
HELPER="$BIN_DIR/${APP}-helper"
INSTALLED_SCRIPT="$BIN_DIR/${APP}.sh"
AUTOSTART_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"
AUTOSTART_FILE="$AUTOSTART_DIR/${APP}.desktop"
AUTOSTART_WRAPPER="$BIN_DIR/${APP}-autostart"
DATA_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/$APP"
LAUNCHER_REPO_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-intel-color.sh"
GPU_CONTROL_BACKEND_FILE="$DATA_DIR/flash_gpu_control_backend.py"
GPU_CONTROL_BACKEND_REPO_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash_gpu_control_backend.py"
GPU_COLOR_BACKEND_FILE="$DATA_DIR/flash_gpu_color_backend.py"
GPU_COLOR_BACKEND_REPO_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash_gpu_color_backend.py"
KERNEL_BACKEND_FILE="$DATA_DIR/flash_intel_kernel_backend.py"
KERNEL_BACKEND_REPO_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash_intel_kernel_backend.py"
AUTOTUNE_BACKEND_FILE="$DATA_DIR/flash_intel_autotune.py"
AUTOTUNE_BACKEND_REPO_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash_intel_autotune.py"
COLOR_PIPELINE_FILE="$DATA_DIR/flash_intel_color_pipeline.py"
COLOR_PIPELINE_REPO_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash_intel_color_pipeline.py"
CTM_HELPER="$DATA_DIR/flash-intel-color-ctm-helper"
CTM_RESTORE_FILE="$DATA_DIR/flash_intel_ctm_restore.py"
CTM_RESTORE_REPO_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash_intel_ctm_restore.py"
AUTOTUNE_SERVICE_FILE="$DATA_DIR/flash_intel_autotune_service.py"
AUTOTUNE_SERVICE_REPO_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash_intel_autotune_service.py"
SYSTEM_AUTOTUNE_SERVICE="/usr/libexec/flash-intel-autotune-service.py"
SYSTEM_AUTOTUNE_MODULE_DIR="/usr/lib/flash-intel-color"
SYSTEMD_AUTOTUNE_UNIT="/etc/systemd/system/flash-intel-autotune@.service"
SYSTEMD_AUTOTUNE_UNIT_NAME="flash-intel-autotune@"
CTM_SOURCE_REPO_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-intel-ctm.c"
KMS_CTM_HELPER="$DATA_DIR/flash-intel-kms-ctm"
KMS_CTM_SOURCE_REPO_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-intel-kms-ctm.c"
SYSTEM_KMS_CTM_HELPER="/usr/libexec/flash-intel-kms-ctm"
DDC_MODULE_FILE="$DATA_DIR/flash_intel_ddc.py"
DDC_MODULE_REPO_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash_intel_ddc.py"
DISPLAY_BACKEND_FILE="$DATA_DIR/flash_intel_display_backend.py"
DISPLAY_BACKEND_REPO_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash_intel_display_backend.py"
MEMORY_BACKEND_FILE="$DATA_DIR/flash_intel_memory_backend.py"
MEMORY_BACKEND_REPO_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash_intel_memory_backend.py"
FAN_BACKEND_FILE="$DATA_DIR/flash_fan_control_backend.py"
FAN_BACKEND_REPO_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash_fan_control_backend.py"
GAMING_BACKEND_FILE="$DATA_DIR/flash_intel_gaming_backend.py"
GAMING_BACKEND_REPO_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash_intel_gaming_backend.py"
SYSTEM_KERNEL_HELPER="/usr/libexec/flash-intel-kernel-control"
SYSTEMD_RESTORE_UNIT="/etc/systemd/system/flash-intel-hardware-restore@.service"
SYSTEMD_RESTORE_UNIT_NAME="flash-intel-hardware-restore@"

BRIGHTNESS=0
CONTRAST=100
GAMMA=1.00
RED=100
GREEN=100
BLUE=100
BACKEND=auto
QUIET=0
TARGET_OUTPUT=""
OUTPUT_CONFIG_DIR="$CONFIG_DIR/displays"
CONNECTOR_PROPERTY_CONFIG_DIR="$CONFIG_DIR/connector-properties"

info() { printf '[FLASH][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][WARN] %s\n' "$*" >&2; }
error() { printf '[FLASH][ERROR] %s\n' "$*" >&2; }
die() { error "$*"; exit 1; }

usage() {
  cat <<'EOF'
FLASH Intel Color Tuner — headless Linux graphics policy manager

Commands:
  install | repair                 Install the headless CLI and root boot service
  status [--backend auto|x11|kms]  Inspect display-color backend availability
  apply [--backend auto|x11|kms]   Restore saved display, connector and color settings
  set [options]                   Apply and persist global/per-output color values
  preview [options]               Temporarily apply a per-output color profile
  reset [--backend auto|x11|kms]  Restore neutral gamma values
  autotune show                    Show the saved persistent Auto-Tune policy
  autotune set-profile PROFILE     Persist auto|balanced|performance|max-performance|battery|gaming
  autotune enable|disable          Enable/disable the root systemd policy service
  autotune video show|set-profile  Persist Standard/Cinema/Vivid/Low-light/Natural MPV settings
  autotune video reset             Remove only FLASH-managed MPV settings
  autotune gpu-limit set BDF W     Save an explicit AMD/NVIDIA GPU power limit in watts
  autotune gpu-limit clear BDF     Remove one saved GPU power limit
  autotune gpu-limit set BDF W     Persist a driver-bounded AMD/NVIDIA power cap
  autotune gpu-limit clear BDF     Remove a saved GPU power cap
  save-display --output ...        Save accepted display mode for X11 login restore
  save-connector-property ...      Save accepted DRM connector setting
  reset-display                    Remove saved display-mode restoration
  autostart enable|disable         Enable/disable boot tuning and login color restore
  uninstall                        Remove FLASH services and managed binaries
  help

Color options:
  --brightness -50..50            Gamma LUT brightness offset
  --contrast 0..200               Gamma LUT contrast
  --gamma 0.10..3.00              Gamma correction
  --red 0..200 --green 0..200 --blue 0..200
  --output NAME                   Apply and save one XRandR output profile
  --backend auto|x11|kms          X11 RandR or legacy DRM/KMS gamma backend

Persistent Auto-Tune:
  auto             Balanced on AC; capped battery profile when on battery
  balanced         Restore the active driver's default dynamic frequency range
  performance      Request the driver-advertised efficient-to-maximum range
  max-performance  Request RP0 as the fixed GT frequency; disable supported runtime PM
  battery          Cap the GPU request at the driver's efficient frequency
  gaming           Same capability-bounded GPU request as performance

  max-performance also selects the OS performance power profile, holds PCI
  runtime power control at "on", and disables i915 RC6 when writable. Xe RC6
  is not user-disableable through a supported driver control; thermal and
  firmware protections remain active.

The root service checks Intel i915/Xe and AMD DPM controls every 30 seconds,
detects AC or battery, re-detects PCI devices and reapplies your saved policy.
Optional AMD/NVIDIA power limits are applied only for PCI devices and watt values
you explicitly save; the active driver range is validated on every cycle.
No firmware, MSR, MMIO, debugfs or raw kernel-memory access is used.

Automatic desktop defaults:
  Color            Neutral SDR baseline; active colord ICC profiles are preserved
  Power            Performance profile via power-profiles-daemon when safe
  Video            MPV Standard profile for new configurations; existing choices preserved
  Wayland          Color output remains compositor/colord managed

Display mode and color profiles restore in the logged-in user session because
X11 gamma/CTM and Wayland color management are display-server owned. Video and
game enhancements remain per-application (MPV/GameScope/Mesa launch profiles),
not global kernel switches.
EOF
}

wait_for_package_manager() {
  local tries=0
  while pgrep -x apt >/dev/null 2>&1 || pgrep -x apt-get >/dev/null 2>&1 || pgrep -x dpkg >/dev/null 2>&1; do
    tries=$((tries + 1))
    if (( tries >= 60 )); then
      die "APT/dpkg is still running. Wait for it to finish, then rerun this script. Do not delete lock files."
    fi
    info "APT/dpkg is busy; waiting safely ($((tries * 2))/120 seconds)..."
    sleep 2
  done
}

# A curl | bash installer has a pipe on stdin even when launched from a terminal.
# sudo can still prompt through /dev/tty, so never use stdin's TTY state as the
# test for whether the user can authorize a privileged operation.
has_interactive_terminal() {
  if [[ -t 0 ]]; then
    return 0
  fi
  [[ -r /dev/tty && -w /dev/tty ]]
}

authorize_sudo() {
  (( EUID == 0 )) && return 0
  command -v sudo >/dev/null 2>&1 || die "sudo is required for system package and helper installation."
  has_interactive_terminal || die "Administrator authorization requires an interactive terminal. Run this command from a desktop terminal; the documented curl | bash installer is supported."
  info "Requesting administrator authorization through the controlling terminal..."
  sudo -v || die "sudo authorization failed. No system packages or privileged helpers were changed."
}


install_optional_evdi() {
  command -v modinfo >/dev/null 2>&1 && modinfo -n evdi >/dev/null 2>&1 && {
    info "EVDI virtual display kernel module is already available."
    return 0
  }
  command -v apt-cache >/dev/null 2>&1 || {
    warn "APT is unavailable; optional EVDI virtual displays cannot be installed automatically."
    return 0
  }

  local candidate headers_package headers_candidate
  candidate="$(apt-cache policy evdi-dkms 2>/dev/null | awk '$1 == "Candidate:" { print $2; exit }')"
  if [[ -z "$candidate" || "$candidate" == "(none)" ]]; then
    warn "evdi-dkms is not available in the configured repositories. Physical display controls remain available; EVDI virtual displays will be unavailable."
    return 0
  fi

  headers_package="linux-headers-$(uname -r)"
  local headers_state
  headers_state="$(dpkg-query -W -f='${db:Status-Status}' "$headers_package" 2>/dev/null || true)"
  if [[ "$headers_state" != "installed" ]]; then
    headers_candidate="$(apt-cache policy "$headers_package" 2>/dev/null | awk '$1 == "Candidate:" { print $2; exit }')"
    if [[ -z "$headers_candidate" || "$headers_candidate" == "(none)" ]]; then
      warn "EVDI is available, but matching headers for the running kernel ($headers_package) are not available. Install matching kernel headers before enabling EVDI."
      return 0
    fi
  fi

  local -a apt_cmd=(apt-get)
  if (( EUID != 0 )); then
    if has_interactive_terminal && command -v sudo >/dev/null 2>&1; then
      authorize_sudo
      apt_cmd=(sudo -n apt-get)
    elif command -v pkexec >/dev/null 2>&1; then
      apt_cmd=(pkexec /usr/bin/apt-get)
    else
      warn "EVDI is available but neither sudo nor pkexec can authorize package installation."
      return 0
    fi
  fi

  wait_for_package_manager
  info "Installing optional EVDI DKMS support and headers for the running kernel..."
  if ! "${apt_cmd[@]}" install -y --no-install-recommends dkms "$headers_package" evdi-dkms; then
    warn "EVDI DKMS installation failed. Check kernel-header availability and Secure Boot module-signing requirements."
    return 0
  fi
  if command -v modinfo >/dev/null 2>&1 && modinfo -n evdi >/dev/null 2>&1; then
    info "EVDI kernel module is installed. It will not be loaded or made persistent until enabled from Virtual Displays."
  else
    warn "EVDI package installation completed, but the module is not available for the running kernel. Check DKMS build logs and Secure Boot."
  fi
}

install_optional_gamescope() {
  command -v gamescope >/dev/null 2>&1 && return 0
  local candidate
  candidate="$(apt-cache policy gamescope 2>/dev/null | awk '$1 == "Candidate:" { print $2; exit }')"
  if [[ -z "$candidate" || "$candidate" == "(none)" ]]; then
    warn "Gamescope is not available from the currently configured APT repositories. FSR/NIS wrapper controls will remain unavailable; native in-game DLSS/FSR/XeSS profiles still work."
    return 0
  fi
  local -a optional_apt=(apt-get)
  if (( EUID != 0 )); then
    if ! command -v sudo >/dev/null 2>&1; then
      warn "Gamescope is available but sudo is unavailable; install it with: sudo apt install gamescope"
      return 0
    fi
    if ! has_interactive_terminal; then
      warn "Gamescope is available, but its optional package installation needs an interactive terminal for sudo."
      return 0
    fi
    authorize_sudo
    optional_apt=(sudo -n apt-get)
  fi
  wait_for_package_manager
  info "Installing optional Gamescope spatial upscaling support..."
  if ! "${optional_apt[@]}" install -y --no-install-recommends gamescope; then
    warn "Gamescope installation failed or was unavailable. Other FLASH graphics features remain installed."
  fi
}

install_optional_intel_graphics() {
  local has_intel=0 vendor_path device_dir class candidate package state
  for vendor_path in /sys/bus/pci/devices/*/vendor; do
    [[ -r "$vendor_path" ]] || continue
    [[ "$(cat "$vendor_path" 2>/dev/null || true)" == "0x8086" ]] || continue
    device_dir="${vendor_path%/vendor}"
    class="$(cat "$device_dir/class" 2>/dev/null || true)"
    if [[ "$class" == 0x03* ]]; then
      has_intel=1
      break
    fi
  done
  (( has_intel )) || return 0

  local -a candidates=()
  for package in firmware-intel-graphics intel-gpu-tools intel-media-va-driver i965-va-driver; do
    state="$(dpkg-query -W -f='${db:Status-Status}' "$package" 2>/dev/null || true)"
    [[ "$state" == "installed" ]] && continue
    candidate="$(apt-cache policy "$package" 2>/dev/null | awk '$1 == "Candidate:" { print $2; exit }')"
    if [[ -n "$candidate" && "$candidate" != "(none)" ]]; then
      candidates+=("$package")
    else
      warn "Optional Intel graphics package $package has no APT candidate; its related telemetry or media feature may be unavailable."
    fi
  done
  (( ${#candidates[@]} > 0 )) || return 0

  local -a apt_cmd=(apt-get)
  if (( EUID != 0 )); then
    command -v sudo >/dev/null 2>&1 || {
      warn "Optional Intel graphics packages are available but sudo is unavailable; install them manually if needed: ${candidates[*]}"
      return 0
    }
    if ! has_interactive_terminal; then
      warn "Optional Intel graphics packages were detected, but installation needs an interactive terminal for sudo."
      return 0
    fi
    authorize_sudo
    apt_cmd=(sudo -n apt-get)
  fi
  wait_for_package_manager
  info "Installing optional Intel graphics firmware, telemetry and media packages for the detected Intel display controller..."
  "${apt_cmd[@]}" install -y --no-install-recommends "${candidates[@]}" || {
    warn "One or more optional Intel graphics packages could not be installed. The core FLASH control panel remains available."
    return 0
  }
}

install_optional_amd_firmware() {
  local has_amd=0 vendor_path device_dir class candidate package state
  for vendor_path in /sys/bus/pci/devices/*/vendor; do
    [[ -r "$vendor_path" ]] || continue
    [[ "$(cat "$vendor_path" 2>/dev/null || true)" == "0x1002" ]] || continue
    device_dir="${vendor_path%/vendor}"
    class="$(cat "$device_dir/class" 2>/dev/null || true)"
    if [[ "$class" == 0x03* ]]; then
      has_amd=1
      break
    fi
  done
  (( has_amd )) || return 0
  package="firmware-amd-graphics"
  state="$(dpkg-query -W -f='${db:Status-Status}' "$package" 2>/dev/null || true)"
  [[ "$state" == "installed" ]] && {
    info "AMD graphics firmware package is already installed."
    return 0
  }
  command -v apt-cache >/dev/null 2>&1 || {
    warn "AMD graphics firmware package lookup is unavailable; using firmware already present on the system."
    return 0
  }
  candidate="$(apt-cache policy "$package" 2>/dev/null | awk '$1 == "Candidate:" { print $2; exit }')"
  if [[ -z "$candidate" || "$candidate" == "(none)" ]]; then
    warn "No APT candidate for firmware-amd-graphics. Check that the non-free-firmware repository is enabled if this AMD GPU needs external firmware."
    return 0
  fi
  local -a apt_cmd=(apt-get)
  if (( EUID != 0 )); then
    command -v sudo >/dev/null 2>&1 || {
      warn "AMD firmware is available but sudo is unavailable; install it with: sudo apt install firmware-amd-graphics"
      return 0
    }
    if ! has_interactive_terminal; then
      warn "AMD firmware is available, but installation needs an interactive terminal for sudo."
      return 0
    fi
    authorize_sudo
    apt_cmd=(sudo -n apt-get)
  fi
  wait_for_package_manager
  info "Installing AMD graphics firmware for the detected AMD display controller..."
  "${apt_cmd[@]}" install -y --no-install-recommends "$package" || {
    warn "AMD firmware installation failed. The existing kernel/Mesa stack was left unchanged."
    return 0
  }
}

install_optional_power_profiles_daemon() {
  command -v systemctl >/dev/null 2>&1 || {
    warn "systemctl is unavailable; automatic system power-profile management is not available."
    return 0
  }

  local unit state candidate package_state
  for unit in tlp.service auto-cpufreq.service; do
    if systemctl is-active --quiet "$unit" 2>/dev/null; then
      warn "$unit is active; leaving the existing power manager in control. FLASH will not install or compete with power-profiles-daemon."
      return 0
    fi
    state="$(systemctl is-enabled "$unit" 2>/dev/null || true)"
    case "$state" in
      enabled|enabled-runtime|linked|linked-runtime)
        warn "$unit is enabled; preserving that power manager and skipping power-profiles-daemon."
        return 0
        ;;
    esac
  done

  package_state="$(dpkg-query -W -f='${db:Status-Status}' power-profiles-daemon 2>/dev/null || true)"
  if [[ "$package_state" != "installed" ]]; then
    command -v apt-cache >/dev/null 2>&1 || {
      warn "APT package metadata is unavailable; install power-profiles-daemon manually to expose the system performance profile."
      return 0
    }
    candidate="$(apt-cache policy power-profiles-daemon 2>/dev/null | awk '$1 == "Candidate:" { print $2; exit }')"
    if [[ -z "$candidate" || "$candidate" == "(none)" ]]; then
      warn "No APT candidate for power-profiles-daemon; driver-level tuning remains available."
      return 0
    fi

    local -a apt_cmd=(apt-get)
    if (( EUID != 0 )); then
      command -v sudo >/dev/null 2>&1 || {
        warn "power-profiles-daemon is available but sudo is missing; install it manually if system power-profile control is required."
        return 0
      }
      has_interactive_terminal || {
        warn "power-profiles-daemon installation requires an interactive administrator session; skipping the optional package."
        return 0
      }
      authorize_sudo
      apt_cmd=(sudo -n apt-get)
    fi
    wait_for_package_manager
    info "Installing power-profiles-daemon for reversible system performance-profile control..."
    DEBIAN_FRONTEND=noninteractive "${apt_cmd[@]}" -o Dpkg::Use-Pty=0 install -y --no-install-recommends power-profiles-daemon || {
      warn "power-profiles-daemon could not be installed; FLASH will keep its supported Intel driver-level tuning."
      return 0
    }
  fi

  if ! command -v powerprofilesctl >/dev/null 2>&1; then
    warn "power-profiles-daemon is installed but powerprofilesctl is unavailable; system power-profile selection will be skipped."
    return 0
  fi
  if ! run_privileged_command /usr/bin/systemctl enable power-profiles-daemon.service; then
    warn "power-profiles-daemon could not be enabled; FLASH will report unavailable system power profiles."
    return 0
  fi
  if ! run_privileged_command /usr/bin/systemctl start power-profiles-daemon.service; then
    warn "power-profiles-daemon could not be started; FLASH will report unavailable system power profiles."
    return 0
  fi
  info "Enabled and started power-profiles-daemon; FLASH can now select and verify the performance profile."
}

install_dependencies() {
  # Complete package set for FLASH display, colour, gaming, telemetry and video features.
  # dpkg-query avoids unnecessary updates when every dependency is already present.
  info "Checking required FLASH packages and build tools..."
  local -a required_packages=(
    build-essential pkg-config libx11-dev libxrandr-dev libdrm-dev
    python3 x11-xserver-utils x11-utils xcvt
    curl ca-certificates pkexec
    ddcutil i2c-tools colord xiccd
    mpv vainfo libva2 libva-drm2 libva-x11-2
    mesa-va-drivers
    libvulkan1 mesa-vulkan-drivers vulkan-tools mesa-utils mangohud
    pciutils lshw acpi lm-sensors fancontrol dmidecode usbutils util-linux procps kmod
  )
  local missing=0 package state
  local -a missing_packages=()
  for package in "${required_packages[@]}"; do
    state="$(dpkg-query -W -f='${db:Status-Status}' "$package" 2>/dev/null || true)"
    if [[ "$state" != "installed" ]]; then
      missing=1
      missing_packages+=("$package")
    fi
  done

  if (( ! missing )) &&
     pkg-config --exists xrandr x11 libdrm 2>/dev/null &&
     command -v cc >/dev/null 2>&1 &&
     command -v xrandr >/dev/null 2>&1 &&
     command -v curl >/dev/null 2>&1 &&
     command -v ddcutil >/dev/null 2>&1 &&
     command -v colormgr >/dev/null 2>&1 &&
     command -v mpv >/dev/null 2>&1 &&
     command -v vainfo >/dev/null 2>&1 &&
     command -v vulkaninfo >/dev/null 2>&1 &&
     command -v glxinfo >/dev/null 2>&1 &&
     command -v mangohud >/dev/null 2>&1 &&
     command -v pkexec >/dev/null 2>&1 &&
     command -v cvt >/dev/null 2>&1 &&
     command -v xdpyinfo >/dev/null 2>&1 &&
     command -v dmidecode >/dev/null 2>&1 &&
     command -v lsusb >/dev/null 2>&1 &&
     command -v lsblk >/dev/null 2>&1 &&
     command -v lscpu >/dev/null 2>&1 &&
     command -v free >/dev/null 2>&1 &&
     command -v lsmod >/dev/null 2>&1 &&
     command -v modinfo >/dev/null 2>&1 &&
     command -v systemctl >/dev/null 2>&1; then
    info "Required package and command checks passed."
    info "Checking optional vendor firmware, Gamescope and EVDI support..."
    install_optional_intel_graphics
    install_optional_amd_firmware
    install_optional_power_profiles_daemon
    install_optional_gamescope
    install_optional_evdi
    info "All FLASH required and feature dependencies are already installed."
    return 0
  fi

  if (( ${#missing_packages[@]} > 0 )); then
    info "Missing required APT packages: ${missing_packages[*]}"
  else
    info "Required packages are installed, but one or more required commands or development metadata are missing."
  fi
  command -v apt-get >/dev/null 2>&1 || die "Automatic dependency installation requires apt-get (Kali/Debian). Install the FLASH package dependencies manually on this distribution."
  wait_for_package_manager
  local -a apt_cmd=(apt-get)
  if (( EUID != 0 )); then
    authorize_sudo
    apt_cmd=(sudo -n apt-get)
  fi
  info "APT index refresh can take a while; package installation starts immediately after it."
  "${apt_cmd[@]}" -o Dpkg::Use-Pty=0 -o Acquire::Retries=2 -o Acquire::http::Timeout=45 -o Acquire::https::Timeout=45 update
  wait_for_package_manager
  info "Installing compiler, DRM/XRandR CLI helpers, DDC/CI, ICC, MPV, VA-API, Vulkan, MangoHud and hardware inventory tools..."
  DEBIAN_FRONTEND=noninteractive "${apt_cmd[@]}" -o Dpkg::Use-Pty=0 install -y --no-install-recommends "${required_packages[@]}"

  pkg-config --exists xrandr x11 libdrm || die "Development packages were installed, but pkg-config cannot locate xrandr/x11/libdrm."
  command -v cc >/dev/null 2>&1 || die "A C compiler is still unavailable after installing build-essential."
  command -v xrandr >/dev/null 2>&1 || die "xrandr is still unavailable after installing x11-xserver-utils."
  command -v ddcutil >/dev/null 2>&1 || die "ddcutil is still unavailable after dependency installation."
  command -v colormgr >/dev/null 2>&1 || die "colormgr is still unavailable after installing colord."
  command -v mpv >/dev/null 2>&1 || die "MPV is still unavailable after dependency installation."
  command -v vainfo >/dev/null 2>&1 || die "vainfo is still unavailable after installing VA-API diagnostics."
  command -v vulkaninfo >/dev/null 2>&1 || die "vulkaninfo is still unavailable after installing vulkan-tools."
  command -v glxinfo >/dev/null 2>&1 || die "glxinfo is still unavailable after installing mesa-utils."
  command -v mangohud >/dev/null 2>&1 || die "MangoHud is still unavailable after installing mangohud."
  command -v pkexec >/dev/null 2>&1 || die "pkexec is still unavailable after installing the pkexec package."
  command -v cvt >/dev/null 2>&1 || die "cvt is still unavailable after installing xcvt."
  command -v xdpyinfo >/dev/null 2>&1 || die "xdpyinfo is still unavailable after installing x11-utils."
  command -v dmidecode >/dev/null 2>&1 || die "dmidecode is unavailable after installing hardware inventory dependencies."
  command -v lsusb >/dev/null 2>&1 || die "lsusb is unavailable after installing usbutils."
  command -v lsblk >/dev/null 2>&1 || die "lsblk is unavailable after installing util-linux."
  command -v lscpu >/dev/null 2>&1 || die "lscpu is unavailable after installing util-linux."
  command -v free >/dev/null 2>&1 || die "free is unavailable after installing procps."
  command -v lsmod >/dev/null 2>&1 || die "lsmod is unavailable after installing kmod."
  command -v modinfo >/dev/null 2>&1 || die "modinfo is unavailable after installing kmod."
  command -v systemctl >/dev/null 2>&1 || die "systemctl is unavailable; FLASH root inventory requires systemd tools."
  install_optional_intel_graphics
  install_optional_amd_firmware
  install_optional_power_profiles_daemon
  install_optional_gamescope
  install_optional_evdi
}

fetch_file() {
  local url="$1" destination="$2" separator="?"
  [[ "$url" == *\?* ]] && separator="&"
  local cache_url="${url}${separator}flash_cache=headless-graphics-v1"
  curl --fail --location --silent --show-error --retry 3 --retry-delay 2 \
    --connect-timeout 15 --max-time 180 --proto '=https' --proto-redir '=https' --tlsv1.2 \
    -H 'Cache-Control: no-cache' -H 'Pragma: no-cache' \
    "$cache_url" --output "$destination"
}

run_as_desktop_user() {
  local requested_command="$1"
  shift
  (( EUID == 0 )) || return 0
  local desktop_user="${SUDO_USER:-}"
  [[ -n "$desktop_user" && "$desktop_user" != root ]] ||
    die "Run FLASH from your logged-in desktop account, without sudo. The installer will request sudo only for privileged system changes."

  local passwd_entry uid gid desktop_home
  passwd_entry="$(getent passwd "$desktop_user" 2>/dev/null || true)"
  [[ -n "$passwd_entry" ]] || die "Could not resolve the invoking desktop user '$desktop_user'."
  IFS=: read -r _ _ uid gid _ desktop_home _ <<< "$passwd_entry"
  [[ "$uid" =~ ^[0-9]+$ && "$gid" =~ ^[0-9]+$ && "$desktop_home" == /* && "$desktop_home" != "/" ]] ||
    die "The invoking desktop account has an invalid home-directory record."

  # Previous sudo-based builds may have left only FLASH-owned user directories
  # root-owned. Repair only exact FLASH namespaces, and never traverse a
  # symlinked HOME/.config/.local/Desktop parent.
  local app_owned_path
  if [[ -d "$desktop_home" && ! -L "$desktop_home" &&
        -d "$desktop_home/.config" && ! -L "$desktop_home/.config" &&
        -d "$desktop_home/.config/flash-intel-color" &&
        ! -L "$desktop_home/.config/flash-intel-color" ]]; then
    chown -hR -- "$uid:$gid" "$desktop_home/.config/flash-intel-color" ||
      die "Could not repair ownership of the FLASH-owned configuration directory."
  fi
  if [[ -d "$desktop_home" && ! -L "$desktop_home" &&
        -d "$desktop_home/.local" && ! -L "$desktop_home/.local" ]]; then
    if [[ -d "$desktop_home/.local/share" && ! -L "$desktop_home/.local/share" ]]; then
      if [[ -d "$desktop_home/.local/share/flash-intel-color" &&
            ! -L "$desktop_home/.local/share/flash-intel-color" ]]; then
        chown -hR -- "$uid:$gid" "$desktop_home/.local/share/flash-intel-color" ||
          die "Could not repair ownership of the FLASH-owned application-data directory."
      fi
      if [[ -d "$desktop_home/.local/share/applications" &&
            ! -L "$desktop_home/.local/share/applications" ]]; then
        for app_owned_path in \
          "$desktop_home/.local/share/applications/flash-intel-control-center.desktop" \
          "$desktop_home/.local/share/applications/nvidia-control-panel-flash.desktop"; do
          if [[ -f "$app_owned_path" && ! -L "$app_owned_path" ]]; then
            chown -- "$uid:$gid" "$app_owned_path" ||
              die "Could not repair ownership of the FLASH-owned desktop entry."
          fi
        done
      fi
    fi
    if [[ -d "$desktop_home/.local/state" && ! -L "$desktop_home/.local/state" &&
          -d "$desktop_home/.local/state/flash-intel-color" &&
          ! -L "$desktop_home/.local/state/flash-intel-color" ]]; then
      chown -hR -- "$uid:$gid" "$desktop_home/.local/state/flash-intel-color" ||
        die "Could not repair ownership of the FLASH-owned diagnostic state."
    fi
    if [[ -d "$desktop_home/.local/bin" && ! -L "$desktop_home/.local/bin" ]]; then
      for app_owned_path in \
        "$desktop_home/.local/bin/flash-intel-color.sh" \
        "$desktop_home/.local/bin/flash-intel-color-helper" \
        "$desktop_home/.local/bin/flash-intel-color-autostart"; do
        if [[ -f "$app_owned_path" && ! -L "$app_owned_path" ]]; then
          chown -- "$uid:$gid" "$app_owned_path" ||
            die "Could not repair ownership of the FLASH-owned launcher/helper."
        fi
      done
    fi
  fi
  if [[ -d "$desktop_home/Desktop" && ! -L "$desktop_home/Desktop" ]]; then
    for app_owned_path in \
      "$desktop_home/Desktop/FLASH Graphics Control Center.desktop" \
      "$desktop_home/Desktop/NVIDIA Control Panel.desktop"; do
      if [[ -f "$app_owned_path" && ! -L "$app_owned_path" ]]; then
        chown -- "$uid:$gid" "$app_owned_path" ||
          die "Could not repair ownership of the FLASH-owned desktop shortcut."
      fi
    done
  fi
  local download_tmp
  download_tmp="$(mktemp "/tmp/flash-intel-color-user-launcher.XXXXXX.sh")"
  if ! fetch_file "$LAUNCHER_REPO_URL" "$download_tmp" ||
     ! grep -Fq "FLASH_INTEL_COLOR_LAUNCHER_V2" "$download_tmp" ||
     ! bash -n "$download_tmp"; then
    rm -f -- "$download_tmp"
    die "Could not obtain and validate the current FLASH launcher for desktop-user re-entry."
  fi
  chown "$uid:$gid" "$download_tmp"
  chmod 0700 "$download_tmp"

  local key xdg_value xdg_owner
  local -a session_env=()
  for key in DISPLAY WAYLAND_DISPLAY XDG_SESSION_TYPE XDG_CURRENT_DESKTOP; do
    if [[ -n "${!key:-}" ]]; then
      session_env+=("$key=${!key}")
    fi
  done
  if [[ -n "${XAUTHORITY:-}" ]]; then
    case "$XAUTHORITY" in
      "$desktop_home/"*|"/run/user/$uid/"*)
        session_env+=("XAUTHORITY=$XAUTHORITY") ;;
      *)
        warn "Ignoring XAUTHORITY inherited from the privileged shell because it is outside the desktop user's home/runtime directory." ;;
    esac
  fi
  # Never copy root's XDG_CONFIG_HOME/DATA_HOME/STATE_HOME into the desktop
  # process. Preserve an override only when it is below the user's HOME or
  # points to an existing non-symlink directory owned by that user.
  for key in XDG_CONFIG_HOME XDG_DATA_HOME XDG_STATE_HOME; do
    xdg_value="${!key:-}"
    [[ -n "$xdg_value" ]] || continue
    xdg_owner=""
    if [[ "$xdg_value" == "$desktop_home/"* ]]; then
      xdg_owner="$uid"
    elif [[ -d "$xdg_value" && ! -L "$xdg_value" ]]; then
      xdg_owner="$(stat -c %u -- "$xdg_value" 2>/dev/null || true)"
    fi
    if [[ "$xdg_owner" == "$uid" ]]; then
      session_env+=("$key=$xdg_value")
    else
      warn "Ignoring $key inherited from the privileged shell because it is not owned by $desktop_user: $xdg_value"
    fi
  done
  if [[ -d "/run/user/$uid" ]]; then
    session_env+=("XDG_RUNTIME_DIR=/run/user/$uid")
  fi
  if [[ "${DBUS_SESSION_BUS_ADDRESS:-}" == *"/run/user/$uid/"* ]]; then
    session_env+=("DBUS_SESSION_BUS_ADDRESS=$DBUS_SESSION_BUS_ADDRESS")
  elif [[ -S "/run/user/$uid/bus" ]]; then
    session_env+=("DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$uid/bus")
  fi

  info "Re-running '$requested_command' as the logged-in desktop user '$desktop_user'; GUI files will not be installed under /root."
  local result=0
  if command -v sudo >/dev/null 2>&1; then
    sudo -u "$desktop_user" env \
      "HOME=$desktop_home" "USER=$desktop_user" "LOGNAME=$desktop_user" \
      "${session_env[@]}" bash "$download_tmp" "$requested_command" "$@" || result=$?
  else
    rm -f -- "$download_tmp"
    die "sudo is unavailable; cannot safely switch the GUI installation back to '$desktop_user'."
  fi
  rm -f -- "$download_tmp"
  exit "$result"
}

install_kernel_privileged_helper() {
  [[ -f "$KERNEL_BACKEND_FILE" ]] || die "Kernel backend is missing; cannot install the privileged control helper."

  local owner_mode=""
  if [[ -f "$SYSTEM_KERNEL_HELPER" && ! -L "$SYSTEM_KERNEL_HELPER" ]]; then
    owner_mode="$(stat -c '%u:%g:%a' "$SYSTEM_KERNEL_HELPER" 2>/dev/null || true)"
    if [[ "$owner_mode" == "0:0:755" ]] && cmp -s -- "$KERNEL_BACKEND_FILE" "$SYSTEM_KERNEL_HELPER"; then
      info "Root-owned kernel control helper is current: $SYSTEM_KERNEL_HELPER"
      return 0
    fi
  fi

  info "Installing the root-owned, restricted kernel control helper. Authorization is required once."
  if (( EUID == 0 )); then
    install -D -o root -g root -m 0755 "$KERNEL_BACKEND_FILE" "$SYSTEM_KERNEL_HELPER"
  elif has_interactive_terminal && command -v sudo >/dev/null 2>&1; then
    authorize_sudo
    sudo -n install -D -o root -g root -m 0755 "$KERNEL_BACKEND_FILE" "$SYSTEM_KERNEL_HELPER"
  elif command -v pkexec >/dev/null 2>&1; then
    pkexec /usr/bin/install -D -o root -g root -m 0755 "$KERNEL_BACKEND_FILE" "$SYSTEM_KERNEL_HELPER"
  else
    die "Cannot install the root-owned kernel helper. Run this installer in a terminal with sudo or install PolicyKit (pkexec)."
  fi

  owner_mode="$(stat -c '%u:%g:%a' "$SYSTEM_KERNEL_HELPER" 2>/dev/null || true)"
  [[ "$owner_mode" == "0:0:755" ]] || die "Kernel helper ownership or permissions are unsafe: $SYSTEM_KERNEL_HELPER ($owner_mode)."
  info "Verified root-owned kernel helper: $SYSTEM_KERNEL_HELPER"
}

restore_service_user() {
  local candidate="${SUDO_USER:-${LOGNAME:-${USER:-}}}"
  if [[ -z "$candidate" ]]; then candidate="$(id -un 2>/dev/null || true)"; fi
  [[ "$candidate" =~ ^[a-z0-9_][a-z0-9_-]{0,31}$ ]] || die "Cannot determine a safe desktop account name for automatic hardware restore."
  getent passwd "$candidate" >/dev/null 2>&1 || die "Desktop account '$candidate' was not found."
  printf '%s' "$candidate"
}

run_privileged_command() {
  if (( EUID == 0 )); then
    "$@"
  elif has_interactive_terminal && command -v sudo >/dev/null 2>&1; then
    authorize_sudo
    sudo -n "$@"
  elif command -v pkexec >/dev/null 2>&1; then
    pkexec "$@"
  else
    die "Administrator authorization is required to manage the FLASH boot-restore service."
  fi
}

install_kms_ctm_helper() {
  [[ -x "$KMS_CTM_HELPER" ]] || die "The KMS CTM helper was not compiled; refusing to install a missing binary."
  local owner_mode version
  if [[ -e "$SYSTEM_KMS_CTM_HELPER" || -L "$SYSTEM_KMS_CTM_HELPER" ]]; then
    [[ -f "$SYSTEM_KMS_CTM_HELPER" && ! -L "$SYSTEM_KMS_CTM_HELPER" ]] ||
      die "Refusing to overwrite an unexpected KMS CTM helper path."
    owner_mode="$(stat -c '%u:%g:%a' "$SYSTEM_KMS_CTM_HELPER" 2>/dev/null || true)"
    [[ "$owner_mode" == "0:0:755" ]] ||
      die "Refusing to overwrite an unmanaged KMS CTM helper with ownership/mode $owner_mode."
    version="$("$SYSTEM_KMS_CTM_HELPER" --version 2>/dev/null || true)"
    [[ "$version" == "FLASH-KMS-CTM-1" ]] ||
      die "Refusing to overwrite a file that is not a recognised FLASH KMS CTM helper."
  fi
  if [[ -f "$SYSTEM_KMS_CTM_HELPER" ]] && cmp -s -- "$KMS_CTM_HELPER" "$SYSTEM_KMS_CTM_HELPER"; then
    info "Root-owned DRM KMS CTM helper is current: $SYSTEM_KMS_CTM_HELPER"
    return 0
  fi
  info "Installing the fixed root-owned DRM KMS CTM helper. Administrator authorization is required."
  run_privileged_command /usr/bin/install -D -o root -g root -m 0755 "$KMS_CTM_HELPER" "$SYSTEM_KMS_CTM_HELPER"
  owner_mode="$(stat -c '%u:%g:%a' "$SYSTEM_KMS_CTM_HELPER" 2>/dev/null || true)"
  version="$("$SYSTEM_KMS_CTM_HELPER" --version 2>/dev/null || true)"
  [[ "$owner_mode" == "0:0:755" && "$version" == "FLASH-KMS-CTM-1" ]] ||
    die "The installed KMS CTM helper failed its root ownership/version check."
  info "Verified root-owned, non-setuid KMS CTM helper: $SYSTEM_KMS_CTM_HELPER"
}

remove_kms_ctm_helper() {
  [[ -e "$SYSTEM_KMS_CTM_HELPER" || -L "$SYSTEM_KMS_CTM_HELPER" ]] || return 0
  [[ -f "$SYSTEM_KMS_CTM_HELPER" && ! -L "$SYSTEM_KMS_CTM_HELPER" ]] ||
    die "Refusing to remove an unexpected KMS CTM helper path."
  local owner_mode version remaining
  owner_mode="$(stat -c '%u:%g:%a' "$SYSTEM_KMS_CTM_HELPER" 2>/dev/null || true)"
  [[ "$owner_mode" == "0:0:755" ]] ||
    die "Refusing to remove KMS CTM helper with unexpected ownership or mode: $owner_mode."
  version="$("$SYSTEM_KMS_CTM_HELPER" --version 2>/dev/null || true)"
  [[ "$version" == "FLASH-KMS-CTM-1" ]] ||
    die "Refusing to remove an unrecognised KMS CTM helper."
  remaining="$(enabled_restore_instances)"
  if [[ -n "$remaining" ]]; then
    warn "Other desktop accounts still have FLASH hardware restore enabled; keeping the shared KMS CTM helper."
    return 0
  fi
  run_privileged_command /usr/bin/rm -f -- "$SYSTEM_KMS_CTM_HELPER"
  info "Removed the managed root KMS CTM helper."
}

install_kernel_restore_service() {
  [[ -f "$SYSTEM_KERNEL_HELPER" ]] || die "The root-owned kernel helper must be installed before the boot restore service."
  local desktop_user instance tmpdir tmp owner_mode
  desktop_user="$(restore_service_user)"
  instance="${SYSTEMD_RESTORE_UNIT_NAME}${desktop_user}.service"
  tmpdir="$(mktemp -d "${TMPDIR:-/tmp}/flash-intel-hardware-restore.XXXXXX")"
  tmp="$tmpdir/flash-intel-hardware-restore@.service"
  cat > "$tmp" <<'EOF'
# Managed by FLASH Intel Graphics Control Center. Do not edit in place.
[Unit]
Description=FLASH hardware profile restore for desktop account %i
Documentation=https://github.com/flashhez777/linux-tools
After=systemd-modules-load.service systemd-udev-settle.service display-manager.service
Wants=systemd-udev-settle.service
ConditionPathExists=/usr/libexec/flash-intel-kernel-control

[Service]
Type=oneshot
ExecStart=/usr/bin/python3 /usr/libexec/flash-intel-kernel-control restore-user-profiles --user %i
TimeoutStartSec=90
UMask=0077
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=full
ProtectHome=read-only
ProtectKernelModules=yes
ProtectKernelTunables=no
ProtectControlGroups=yes
RestrictAddressFamilies=AF_UNIX
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=graphical.target
EOF
  if ! systemd-analyze verify "$tmp" >/dev/null 2>&1; then
    rm -rf -- "$tmpdir"
    die "The FLASH boot-restore systemd unit failed verification."
  fi
  if [[ -e "$SYSTEMD_RESTORE_UNIT" || -L "$SYSTEMD_RESTORE_UNIT" ]]; then
    [[ -f "$SYSTEMD_RESTORE_UNIT" && ! -L "$SYSTEMD_RESTORE_UNIT" ]] ||
      { rm -rf -- "$tmpdir"; die "Refusing to overwrite an unexpected restore-unit path."; }
    grep -Fq "# Managed by FLASH Intel Graphics Control Center." "$SYSTEMD_RESTORE_UNIT" ||
      { rm -rf -- "$tmpdir"; die "Refusing to overwrite an unmanaged systemd restore unit."; }
  fi
  owner_mode="$(stat -c '%u:%g:%a' "$SYSTEMD_RESTORE_UNIT" 2>/dev/null || true)"
  if [[ "$owner_mode" == "0:0:644" ]] && cmp -s -- "$tmp" "$SYSTEMD_RESTORE_UNIT"; then
    rm -rf -- "$tmpdir"
    if /usr/bin/systemctl is-enabled "$instance" >/dev/null 2>&1; then
      info "FLASH boot-time hardware restore is already enabled for $desktop_user."
      return 0
    fi
    run_privileged_command /usr/bin/systemctl daemon-reload
    run_privileged_command /usr/bin/systemctl enable "$instance"
  if ! run_privileged_command /usr/bin/systemctl start "$instance"; then
    warn "Boot-time hardware restore is enabled, but the first boot restore did not complete. Inspect: sudo journalctl -u $instance -n 40 --no-pager"
  fi
    info "Enabled boot-time iGPU frequency and panel-brightness restore for $desktop_user."
    return 0
  fi
  if (( EUID == 0 )); then
    install -D -o root -g root -m 0644 "$tmp" "$SYSTEMD_RESTORE_UNIT"
  elif has_interactive_terminal && command -v sudo >/dev/null 2>&1; then
    authorize_sudo
    sudo -n install -D -o root -g root -m 0644 "$tmp" "$SYSTEMD_RESTORE_UNIT"
  elif command -v pkexec >/dev/null 2>&1; then
    pkexec /usr/bin/install -D -o root -g root -m 0644 "$tmp" "$SYSTEMD_RESTORE_UNIT"
  else
    rm -rf -- "$tmpdir"
    die "Cannot install the FLASH root hardware restore unit without administrator authorization."
  fi
  rm -rf -- "$tmpdir"
  owner_mode="$(stat -c '%u:%g:%a' "$SYSTEMD_RESTORE_UNIT" 2>/dev/null || true)"
  [[ "$owner_mode" == "0:0:644" ]] || die "The FLASH hardware restore unit has unsafe ownership or mode: $owner_mode."
  run_privileged_command /usr/bin/systemctl daemon-reload
  run_privileged_command /usr/bin/systemctl enable "$instance"
    if ! run_privileged_command /usr/bin/systemctl start "$instance"; then
      warn "Boot-time hardware restore is enabled, but the first boot restore did not complete. Inspect: sudo journalctl -u $instance -n 40 --no-pager"
    fi
  info "Enabled boot-time iGPU frequency and panel-brightness restore for $desktop_user."
}

enabled_restore_instances() {
  local listing=""
  listing="$(run_privileged_command /usr/bin/systemctl list-unit-files --type=service --no-legend 'flash-intel-hardware-restore@*.service' 2>/dev/null)" || listing=""
  awk '$2 == "enabled" { print $1 }' <<<"$listing"
}

remove_kernel_restore_service() {
  local desktop_user instance owner_mode remaining
  desktop_user="$(restore_service_user)"
  instance="${SYSTEMD_RESTORE_UNIT_NAME}${desktop_user}.service"
  if [[ -e "$SYSTEMD_RESTORE_UNIT" || -L "$SYSTEMD_RESTORE_UNIT" ]]; then
    [[ -f "$SYSTEMD_RESTORE_UNIT" && ! -L "$SYSTEMD_RESTORE_UNIT" ]] ||
      die "Refusing to remove an unexpected FLASH systemd restore-unit path."
    grep -Fq "# Managed by FLASH Intel Graphics Control Center." "$SYSTEMD_RESTORE_UNIT" ||
      die "Refusing to remove an unmanaged systemd restore unit."
    owner_mode="$(stat -c '%u:%g:%a' "$SYSTEMD_RESTORE_UNIT" 2>/dev/null || true)"
    [[ "$owner_mode" == "0:0:644" ]] ||
      die "Refusing to remove a restore unit with unexpected ownership or mode: $owner_mode."
    run_privileged_command /usr/bin/systemctl disable --now "$instance" >/dev/null 2>&1 || true
    remaining="$(enabled_restore_instances | grep -Fxv "$instance" || true)"
    if [[ -n "$remaining" ]]; then
      info "Other desktop accounts still use the FLASH boot restore service; keeping the shared unit file."
      return 0
    fi
    run_privileged_command /usr/bin/rm -f -- "$SYSTEMD_RESTORE_UNIT"
    run_privileged_command /usr/bin/systemctl daemon-reload
  fi
}

enabled_autotune_instances() {
  local listing=""
  listing="$(run_privileged_command /usr/bin/systemctl list-unit-files --type=service --no-legend 'flash-intel-autotune@*.service' 2>/dev/null)" || listing=""
  awk '$2 == "enabled" { print $1 }' <<<"$listing"
}

install_autotune_service() {
  [[ -f "$KERNEL_BACKEND_FILE" && -f "$AUTOTUNE_BACKEND_FILE" && -f "$AUTOTUNE_SERVICE_FILE" && -f "$GPU_CONTROL_BACKEND_FILE" ]] || die "Headless Auto-Tune/GPU modules are missing; run repair before enabling the service."
  local desktop_user instance tmpdir unit_tmp owner_mode desktop_home
  desktop_user="$(restore_service_user)"
  desktop_home="$(getent passwd "$desktop_user" | cut -d: -f6)"
  instance="${SYSTEMD_AUTOTUNE_UNIT_NAME}${desktop_user}.service"

  if [[ ! -f "$desktop_home/.config/flash-intel-color/autotune-policy.json" ]]; then
    PYTHONPATH="$DATA_DIR" /usr/bin/python3 "$AUTOTUNE_SERVICE_FILE" configure --profile max-performance --interval 30 || die "Could not create the default persistent Auto-Tune policy."
  else
    PYTHONPATH="$DATA_DIR" /usr/bin/python3 "$AUTOTUNE_SERVICE_FILE" show-policy --user "$desktop_user" >/dev/null || die "The existing Auto-Tune policy is invalid or has unsafe ownership/permissions; refusing to overwrite it."
  fi

  # This installer selects the requested persistent maximum-performance profile.
  # The policy writer retains existing per-GPU power-cap entries.
  PYTHONPATH="$DATA_DIR" /usr/bin/python3 "$AUTOTUNE_SERVICE_FILE" configure --profile max-performance --interval 30 || die "Could not save the persistent maximum-performance profile."

  local system_dir_mode managed_path managed_mode
  if [[ -e "$SYSTEM_AUTOTUNE_MODULE_DIR" || -L "$SYSTEM_AUTOTUNE_MODULE_DIR" ]]; then
    [[ -d "$SYSTEM_AUTOTUNE_MODULE_DIR" && ! -L "$SYSTEM_AUTOTUNE_MODULE_DIR" ]] || die "Refusing to use an unexpected Auto-Tune module directory."
    system_dir_mode="$(stat -c '%u:%g:%a' "$SYSTEM_AUTOTUNE_MODULE_DIR" 2>/dev/null || true)"
    [[ "$system_dir_mode" == "0:0:755" ]] || die "The Auto-Tune module directory must be root:root mode 0755."
  fi
  for managed_path in "$SYSTEM_AUTOTUNE_MODULE_DIR/flash_intel_kernel_backend.py" "$SYSTEM_AUTOTUNE_MODULE_DIR/flash_intel_autotune.py" "$SYSTEM_AUTOTUNE_MODULE_DIR/flash_gpu_control_backend.py"; do
    if [[ -e "$managed_path" || -L "$managed_path" ]]; then
      [[ -f "$managed_path" && ! -L "$managed_path" ]] || die "Refusing to overwrite an unexpected Auto-Tune module path: $managed_path"
      managed_mode="$(stat -c '%u:%g:%a' "$managed_path" 2>/dev/null || true)"
      [[ "$managed_mode" == "0:0:644" ]] || die "Auto-Tune module has unexpected ownership or mode: $managed_path"
    fi
  done
  if [[ -e "$SYSTEM_AUTOTUNE_SERVICE" || -L "$SYSTEM_AUTOTUNE_SERVICE" ]]; then
    [[ -f "$SYSTEM_AUTOTUNE_SERVICE" && ! -L "$SYSTEM_AUTOTUNE_SERVICE" ]] || die "Refusing to overwrite an unexpected Auto-Tune service executable."
    managed_mode="$(stat -c '%u:%g:%a' "$SYSTEM_AUTOTUNE_SERVICE" 2>/dev/null || true)"
    [[ "$managed_mode" == "0:0:755" ]] || die "The existing Auto-Tune service executable has unsafe ownership or mode."
    grep -Fq "FLASH_AUTOTUNE_SERVICE_V1" "$SYSTEM_AUTOTUNE_SERVICE" || die "Refusing to overwrite an unmanaged Auto-Tune service executable."
  fi
  run_privileged_command /usr/bin/install -d -o root -g root -m 0755 "$SYSTEM_AUTOTUNE_MODULE_DIR"
  run_privileged_command /usr/bin/install -D -o root -g root -m 0644 "$KERNEL_BACKEND_FILE" "$SYSTEM_AUTOTUNE_MODULE_DIR/flash_intel_kernel_backend.py"
  run_privileged_command /usr/bin/install -D -o root -g root -m 0644 "$AUTOTUNE_BACKEND_FILE" "$SYSTEM_AUTOTUNE_MODULE_DIR/flash_intel_autotune.py"
  run_privileged_command /usr/bin/install -D -o root -g root -m 0644 "$GPU_CONTROL_BACKEND_FILE" "$SYSTEM_AUTOTUNE_MODULE_DIR/flash_gpu_control_backend.py"
  run_privileged_command /usr/bin/install -D -o root -g root -m 0755 "$AUTOTUNE_SERVICE_FILE" "$SYSTEM_AUTOTUNE_SERVICE"

  tmpdir="$(mktemp -d /tmp/flash-intel-autotune.XXXXXX)"
  unit_tmp="$tmpdir/flash-intel-autotune@.service"
  cat > "$unit_tmp" <<'EOF'
# Managed by FLASH headless Intel Graphics Auto-Tune. Do not edit in place.
[Unit]
Description=FLASH persistent graphics Auto-Tune policy for %i
Documentation=https://github.com/flashhez777/linux-tools
After=local-fs.target systemd-modules-load.service systemd-udev-settle.service
Wants=systemd-udev-settle.service
ConditionPathExists=/usr/libexec/flash-intel-autotune-service.py

[Service]
Type=simple
ExecStart=/usr/bin/python3 -u /usr/libexec/flash-intel-autotune-service.py run --user %i
Restart=on-failure
RestartSec=10
TimeoutStartSec=180
UMask=0077
Nice=5
IOSchedulingClass=idle
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=full
ProtectHome=read-only
ProtectKernelModules=yes
ProtectKernelTunables=no
ProtectControlGroups=yes
RestrictAddressFamilies=AF_UNIX
ReadWritePaths=/sys/class/drm /sys/devices /sys/class/backlight
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF
  if ! systemd-analyze verify "$unit_tmp" >/dev/null 2>&1; then
    rm -rf -- "$tmpdir"
    die "The headless Auto-Tune systemd unit failed verification."
  fi
  if [[ -e "$SYSTEMD_AUTOTUNE_UNIT" || -L "$SYSTEMD_AUTOTUNE_UNIT" ]]; then
    [[ -f "$SYSTEMD_AUTOTUNE_UNIT" && ! -L "$SYSTEMD_AUTOTUNE_UNIT" ]] || { rm -rf -- "$tmpdir"; die "Refusing to overwrite an unexpected Auto-Tune systemd unit path."; }
    grep -Fq "# Managed by FLASH headless Intel Graphics Auto-Tune." "$SYSTEMD_AUTOTUNE_UNIT" || { rm -rf -- "$tmpdir"; die "Refusing to overwrite an unmanaged Auto-Tune systemd unit."; }
  fi
  owner_mode="$(stat -c '%u:%g:%a' "$SYSTEMD_AUTOTUNE_UNIT" 2>/dev/null || true)"
  if [[ "$owner_mode" != "0:0:644" ]] || ! cmp -s -- "$unit_tmp" "$SYSTEMD_AUTOTUNE_UNIT"; then
    run_privileged_command /usr/bin/install -D -o root -g root -m 0644 "$unit_tmp" "$SYSTEMD_AUTOTUNE_UNIT"
  fi
  rm -rf -- "$tmpdir"

  # The persistent service performs the legacy saved brightness/frequency
  # restore once on startup, then follows the selected dynamic policy.
  remove_kernel_restore_service
  run_privileged_command /usr/bin/systemctl daemon-reload
  run_privileged_command /usr/bin/systemctl enable "$instance"
  if ! run_privileged_command /usr/bin/systemctl restart "$instance"; then
    if ! run_privileged_command /usr/bin/systemctl start "$instance"; then
      warn "Auto-Tune service is enabled, but it did not start. Inspect: sudo journalctl -u $instance -n 80 --no-pager"
    fi
  fi
  owner_mode="$(stat -c '%u:%g:%a' "$SYSTEM_AUTOTUNE_SERVICE" 2>/dev/null || true)"
  [[ "$owner_mode" == "0:0:755" ]] || die "The root Auto-Tune service executable has unsafe ownership or mode."
  info "Enabled persistent headless Auto-Tune service: $instance"
}

remove_autotune_service() {
  local desktop_user instance owner_mode remaining managed
  desktop_user="$(restore_service_user)"
  instance="${SYSTEMD_AUTOTUNE_UNIT_NAME}${desktop_user}.service"
  run_privileged_command /usr/bin/systemctl disable --now "$instance" >/dev/null 2>&1 || true
  remaining="$(enabled_autotune_instances | grep -Fxv "$instance" || true)"
  if [[ -n "$remaining" ]]; then
    info "Other users still have FLASH Auto-Tune enabled; retaining shared system service files."
    return 0
  fi
  if [[ -e "$SYSTEMD_AUTOTUNE_UNIT" || -L "$SYSTEMD_AUTOTUNE_UNIT" ]]; then
    [[ -f "$SYSTEMD_AUTOTUNE_UNIT" && ! -L "$SYSTEMD_AUTOTUNE_UNIT" ]] || die "Refusing to remove an unexpected Auto-Tune systemd unit."
    grep -Fq "# Managed by FLASH headless Intel Graphics Auto-Tune." "$SYSTEMD_AUTOTUNE_UNIT" || die "Refusing to remove an unmanaged Auto-Tune systemd unit."
    owner_mode="$(stat -c '%u:%g:%a' "$SYSTEMD_AUTOTUNE_UNIT" 2>/dev/null || true)"
    [[ "$owner_mode" == "0:0:644" ]] || die "Auto-Tune unit has unexpected ownership or mode."
    run_privileged_command /usr/bin/rm -f -- "$SYSTEMD_AUTOTUNE_UNIT"
  fi
  if [[ -e "$SYSTEM_AUTOTUNE_SERVICE" || -L "$SYSTEM_AUTOTUNE_SERVICE" ]]; then
    [[ -f "$SYSTEM_AUTOTUNE_SERVICE" && ! -L "$SYSTEM_AUTOTUNE_SERVICE" ]] || die "Refusing to remove an unexpected Auto-Tune service executable."
    owner_mode="$(stat -c '%u:%g:%a' "$SYSTEM_AUTOTUNE_SERVICE" 2>/dev/null || true)"
    [[ "$owner_mode" == "0:0:755" ]] || die "Auto-Tune service executable has unexpected ownership or mode."
    run_privileged_command /usr/bin/rm -f -- "$SYSTEM_AUTOTUNE_SERVICE"
  fi
  for managed in "$SYSTEM_AUTOTUNE_MODULE_DIR/flash_intel_kernel_backend.py" "$SYSTEM_AUTOTUNE_MODULE_DIR/flash_intel_autotune.py" "$SYSTEM_AUTOTUNE_MODULE_DIR/flash_gpu_control_backend.py"; do
    if [[ -e "$managed" || -L "$managed" ]]; then
      [[ -f "$managed" && ! -L "$managed" ]] || die "Refusing to remove an unexpected Auto-Tune module path: $managed"
      owner_mode="$(stat -c '%u:%g:%a' "$managed" 2>/dev/null || true)"
      [[ "$owner_mode" == "0:0:644" ]] || die "Auto-Tune module has unexpected ownership or mode: $managed"
      run_privileged_command /usr/bin/rm -f -- "$managed"
    fi
  done
  run_privileged_command /usr/bin/rmdir --ignore-fail-on-non-empty "$SYSTEM_AUTOTUNE_MODULE_DIR" 2>/dev/null || true
  run_privileged_command /usr/bin/systemctl daemon-reload
  info "Removed the persistent FLASH Auto-Tune service for $desktop_user."
}

remove_kernel_privileged_helper() {
  remove_kernel_restore_service
  [[ -e "$SYSTEM_KERNEL_HELPER" || -L "$SYSTEM_KERNEL_HELPER" ]] || return 0
  [[ -f "$SYSTEM_KERNEL_HELPER" && ! -L "$SYSTEM_KERNEL_HELPER" ]] || die "Refusing to remove an unexpected non-regular kernel helper path."
  local owner_mode
  owner_mode="$(stat -c '%u:%g:%a' "$SYSTEM_KERNEL_HELPER" 2>/dev/null || true)"
  [[ "$owner_mode" == "0:0:755" ]] || die "Refusing to remove a kernel helper with unexpected ownership or mode: $owner_mode."
  local remaining
  remaining="$(enabled_restore_instances)"
  if [[ -n "$remaining" ]]; then
    warn "Other desktop accounts still have FLASH hardware restore enabled; keeping the shared root kernel helper."
    return 0
  fi
  if (( EUID == 0 )); then
    rm -f -- "$SYSTEM_KERNEL_HELPER"
  elif has_interactive_terminal && command -v sudo >/dev/null 2>&1; then
    authorize_sudo
    sudo -n rm -f -- "$SYSTEM_KERNEL_HELPER"
  elif command -v pkexec >/dev/null 2>&1; then
    pkexec /usr/bin/rm -f -- "$SYSTEM_KERNEL_HELPER"
  else
    die "Cannot remove the root-owned helper. Run uninstall in a terminal with sudo or install PolicyKit (pkexec)."
  fi
  info "Removed root-owned kernel control helper."
}


remove_legacy_gui_artifacts() {
  local desktop_dir="$HOME/Desktop"
  local app_dir="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
  if command -v xdg-user-dir >/dev/null 2>&1; then
    desktop_dir="$(xdg-user-dir DESKTOP 2>/dev/null || printf '%s' "$HOME/Desktop")"
  fi
  [[ "$desktop_dir" = /* ]] || desktop_dir="$HOME/$desktop_dir"
  rm -f -- "$desktop_dir/FLASH Graphics Control Center.desktop" "$desktop_dir/NVIDIA Control Panel.desktop"
  rm -f -- "$app_dir/flash-intel-control-center.desktop" "$app_dir/nvidia-control-panel-flash.desktop"
  rm -f -- "$DATA_DIR/flash-intel-control-center.py"
  info "Removed legacy FLASH GUI launchers and desktop shortcuts; no GUI is installed or started."
}

install_launcher_copy() {
  local source="${BASH_SOURCE[0]:-}" download_tmp=""
  mkdir -p "$BIN_DIR"

  # BASH_SOURCE is empty for "curl ... | bash"; $0 is then the Bash
  # executable, not this script. Never copy an unverified $0 into the launcher path.
  if [[ -n "$source" && -f "$source" ]]; then
    source="$(readlink -f -- "$source")"
    if [[ ! -r "$source" ]] || ! grep -Fq "FLASH_INTEL_COLOR_LAUNCHER_V1" "$source"; then
      source=""
    fi
  else
    source=""
  fi

  # A piped installer has no source filename. Fetch the launcher itself over
  # HTTPS, then verify its identity and Bash syntax before installing it.
  if [[ -z "$source" ]]; then
    download_tmp="$(mktemp "$BIN_DIR/.flash-intel-color-launcher.XXXXXX")"
    if ! fetch_file "$LAUNCHER_REPO_URL" "$download_tmp"; then
      rm -f -- "$download_tmp"
      die "Could not retrieve the FLASH launcher from the trusted HTTPS repository. No desktop shortcut was created."
    fi
    if ! grep -Fq "FLASH_INTEL_COLOR_LAUNCHER_V1" "$download_tmp" || ! bash -n "$download_tmp"; then
      rm -f -- "$download_tmp"
      die "The downloaded FLASH launcher failed identity or Bash syntax validation."
    fi
    source="$download_tmp"
  fi

  if [[ -f "$INSTALLED_SCRIPT" && "$source" -ef "$INSTALLED_SCRIPT" ]]; then
    chmod 0755 "$INSTALLED_SCRIPT"
  else
    install -m 0755 -- "$source" "$INSTALLED_SCRIPT"
  fi
  [[ -z "$download_tmp" ]] || rm -f -- "$download_tmp"
  [[ -x "$INSTALLED_SCRIPT" ]] || die "FLASH launcher installation could not be verified at $INSTALLED_SCRIPT."
}

install_headless_components() {
  info "Installing FLASH headless color, display, video and GPU policy modules..."
  mkdir -p "$DATA_DIR"
  local backend_tmp autotune_tmp service_tmp gpu_control_tmp gpu_color_tmp pipeline_tmp
  local ddc_tmp display_tmp memory_tmp gaming_tmp fan_tmp ctm_restore_tmp
  local ctm_source_tmp ctm_binary_tmp kms_ctm_source_tmp kms_ctm_binary_tmp
  backend_tmp="$(mktemp "$DATA_DIR/.kernel-backend.XXXXXX.py")"
  autotune_tmp="$(mktemp "$DATA_DIR/.autotune-backend.XXXXXX.py")"
  service_tmp="$(mktemp "$DATA_DIR/.autotune-service.XXXXXX.py")"
  gpu_control_tmp="$(mktemp "$DATA_DIR/.gpu-control-backend.XXXXXX.py")"
  gpu_color_tmp="$(mktemp "$DATA_DIR/.gpu-color-backend.XXXXXX.py")"
  pipeline_tmp="$(mktemp "$DATA_DIR/.color-pipeline.XXXXXX.py")"
  ddc_tmp="$(mktemp "$DATA_DIR/.ddc-support.XXXXXX.py")"
  display_tmp="$(mktemp "$DATA_DIR/.display-backend.XXXXXX.py")"
  memory_tmp="$(mktemp "$DATA_DIR/.memory-backend.XXXXXX.py")"
  gaming_tmp="$(mktemp "$DATA_DIR/.gaming-backend.XXXXXX.py")"
  fan_tmp="$(mktemp "$DATA_DIR/.fan-backend.XXXXXX.py")"
  ctm_restore_tmp="$(mktemp "$DATA_DIR/.ctm-restore.XXXXXX.py")"
  ctm_source_tmp="$(mktemp "$DATA_DIR/.ctm-helper.XXXXXX.c")"
  ctm_binary_tmp="$(mktemp "$DATA_DIR/.ctm-helper.XXXXXX")"
  kms_ctm_source_tmp="$(mktemp "$DATA_DIR/.kms-ctm-helper.XXXXXX.c")"
  kms_ctm_binary_tmp="$(mktemp "$DATA_DIR/.kms-ctm-helper.XXXXXX")"

  if ! fetch_file "$KERNEL_BACKEND_REPO_URL" "$backend_tmp" || ! fetch_file "$AUTOTUNE_BACKEND_REPO_URL" "$autotune_tmp" || ! fetch_file "$AUTOTUNE_SERVICE_REPO_URL" "$service_tmp" || ! fetch_file "$GPU_CONTROL_BACKEND_REPO_URL" "$gpu_control_tmp" || ! fetch_file "$GPU_COLOR_BACKEND_REPO_URL" "$gpu_color_tmp" || ! fetch_file "$COLOR_PIPELINE_REPO_URL" "$pipeline_tmp" || ! fetch_file "$DDC_MODULE_REPO_URL" "$ddc_tmp" || ! fetch_file "$DISPLAY_BACKEND_REPO_URL" "$display_tmp" || ! fetch_file "$MEMORY_BACKEND_REPO_URL" "$memory_tmp" || ! fetch_file "$GAMING_BACKEND_REPO_URL" "$gaming_tmp" || ! fetch_file "$FAN_BACKEND_REPO_URL" "$fan_tmp" || ! fetch_file "$CTM_RESTORE_REPO_URL" "$ctm_restore_tmp" || ! fetch_file "$CTM_SOURCE_REPO_URL" "$ctm_source_tmp" || ! fetch_file "$KMS_CTM_SOURCE_REPO_URL" "$kms_ctm_source_tmp"; then
    rm -f -- "$backend_tmp" "$autotune_tmp" "$service_tmp" "$gpu_control_tmp" "$gpu_color_tmp" "$pipeline_tmp" "$ddc_tmp" "$display_tmp" "$memory_tmp" "$gaming_tmp" "$fan_tmp" "$ctm_restore_tmp" "$ctm_source_tmp" "$ctm_binary_tmp" "$kms_ctm_source_tmp" "$kms_ctm_binary_tmp"
    die "Could not retrieve one or more headless FLASH graphics components."
  fi

  if ! /usr/bin/python3 -m py_compile "$backend_tmp" "$autotune_tmp" "$service_tmp" "$gpu_control_tmp" "$gpu_color_tmp" "$pipeline_tmp" "$ddc_tmp" "$display_tmp" "$memory_tmp" "$gaming_tmp" "$fan_tmp" "$ctm_restore_tmp"; then
    rm -f -- "$backend_tmp" "$autotune_tmp" "$service_tmp" "$gpu_control_tmp" "$gpu_color_tmp" "$pipeline_tmp" "$ddc_tmp" "$display_tmp" "$memory_tmp" "$gaming_tmp" "$fan_tmp" "$ctm_restore_tmp" "$ctm_source_tmp" "$ctm_binary_tmp" "$kms_ctm_source_tmp" "$kms_ctm_binary_tmp"
    rm -rf -- "$DATA_DIR/__pycache__"
    die "A downloaded headless FLASH Python module failed syntax validation."
  fi
  if ! cc -O2 -Wall -Wextra -Wpedantic $(pkg-config --cflags xrandr x11) "$ctm_source_tmp" -o "$ctm_binary_tmp" $(pkg-config --libs xrandr x11) -lm; then
    die "The X11 color-transform helper failed to compile."
  fi
  if ! cc -O2 -Wall -Wextra -Wpedantic $(pkg-config --cflags libdrm) "$kms_ctm_source_tmp" -o "$kms_ctm_binary_tmp" $(pkg-config --libs libdrm) -lm; then
    die "The optional root KMS color-transform helper failed to compile."
  fi

  install -m 0644 "$backend_tmp" "$KERNEL_BACKEND_FILE"
  install -m 0644 "$autotune_tmp" "$AUTOTUNE_BACKEND_FILE"
  install -m 0644 "$service_tmp" "$AUTOTUNE_SERVICE_FILE"
  install -m 0644 "$gpu_control_tmp" "$GPU_CONTROL_BACKEND_FILE"
  install -m 0644 "$gpu_color_tmp" "$GPU_COLOR_BACKEND_FILE"
  install -m 0644 "$pipeline_tmp" "$COLOR_PIPELINE_FILE"
  install -m 0644 "$ddc_tmp" "$DDC_MODULE_FILE"
  install -m 0644 "$display_tmp" "$DISPLAY_BACKEND_FILE"
  install -m 0644 "$memory_tmp" "$MEMORY_BACKEND_FILE"
  install -m 0644 "$gaming_tmp" "$GAMING_BACKEND_FILE"
  install -m 0644 "$fan_tmp" "$FAN_BACKEND_FILE"
  install -m 0644 "$ctm_restore_tmp" "$CTM_RESTORE_FILE"
  rm -rf -- "$DATA_DIR/__pycache__"
  PYTHONPATH="$DATA_DIR" /usr/bin/python3 -c 'import flash_intel_kernel_backend, flash_intel_autotune, flash_intel_autotune_service, flash_intel_color_pipeline, flash_intel_ctm_restore, flash_intel_ddc, flash_intel_display_backend, flash_intel_memory_backend, flash_intel_gaming_backend, flash_gpu_control_backend, flash_gpu_color_backend, flash_fan_control_backend' || die "The installed headless Python module graph failed its import check."
  install -m 0755 "$ctm_binary_tmp" "$CTM_HELPER"
  install -m 0755 "$kms_ctm_binary_tmp" "$KMS_CTM_HELPER"
  rm -f -- "$backend_tmp" "$autotune_tmp" "$service_tmp" "$gpu_control_tmp" "$gpu_color_tmp" "$pipeline_tmp" "$ddc_tmp" "$display_tmp" "$memory_tmp" "$gaming_tmp" "$fan_tmp" "$ctm_restore_tmp" "$ctm_source_tmp" "$ctm_binary_tmp" "$kms_ctm_source_tmp" "$kms_ctm_binary_tmp"
  rm -f -- "$DATA_DIR/flash-intel-control-center.py" "$DATA_DIR"/__pycache__/flash-intel-control-center*.pyc
  remove_legacy_gui_artifacts
  local current_video_profile
  current_video_profile="$(PYTHONPATH="$DATA_DIR" /usr/bin/python3 "$AUTOTUNE_SERVICE_FILE" show-video 2>/dev/null || true)"
  if [[ "$current_video_profile" == "not-configured" ]]; then
    PYTHONPATH="$DATA_DIR" /usr/bin/python3 "$AUTOTUNE_SERVICE_FILE" configure-video --profile Standard ||
      warn "Could not install the optional MPV Standard profile; existing user video settings were left unchanged."
  elif [[ "$current_video_profile" == "invalid-or-not-configured" ]]; then
    warn "MPV contains malformed FLASH profile markers; leaving its configuration unchanged."
  else
    info "Preserving the existing MPV profile: $current_video_profile"
  fi
  current_video_profile="$(PYTHONPATH="$DATA_DIR" /usr/bin/python3 "$AUTOTUNE_SERVICE_FILE" show-video 2>/dev/null || true)"
  case "$current_video_profile" in
    Standard|Cinema|Vivid|Low-light|Natural)
      info "Verified persistent MPV video profile: $current_video_profile"
      ;;
    invalid-or-not-configured)
      warn "MPV contains invalid FLASH profile markers; no existing video settings were overwritten."
      ;;
    *)
      warn "No verified FLASH MPV video profile is active."
      ;;
  esac
  info "Headless color, display, MPV/video, GPU telemetry, gaming and kernel policy modules installed."
}

write_helper_source() {
  mkdir -p "$CONFIG_DIR" "$BIN_DIR"
  cat > "$CONFIG_DIR/helper.c" <<'C_SOURCE'
#define _POSIX_C_SOURCE 200809L
#include <X11/Xlib.h>
#include <X11/extensions/Xrandr.h>
#include <xf86drm.h>
#include <xf86drmMode.h>
#include <errno.h>
#include <fcntl.h>
#include <glob.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

struct settings {
    double brightness;
    double contrast;
    double gamma;
    double red;
    double green;
    double blue;
};

static int x11_error_code = 0;

static int x11_error_handler(Display *display, XErrorEvent *event) {
    (void)display;
    x11_error_code = event->error_code;
    return 0;
}

static double clamp01(double x) {
    if (x < 0.0) return 0.0;
    if (x > 1.0) return 1.0;
    return x;
}

static int parse_double(const char *s, double *out) {
    char *end = NULL;
    errno = 0;
    double v = strtod(s, &end);
    if (errno || end == s || *end != '\0' || !isfinite(v)) return -1;
    *out = v;
    return 0;
}

static int parse_settings(int argc, char **argv, struct settings *s) {
    if (argc != 6) return -1;
    if (parse_double(argv[0], &s->brightness) ||
        parse_double(argv[1], &s->contrast) ||
        parse_double(argv[2], &s->gamma) ||
        parse_double(argv[3], &s->red) ||
        parse_double(argv[4], &s->green) ||
        parse_double(argv[5], &s->blue)) return -1;

    if (s->brightness < -50.0 || s->brightness > 50.0 ||
        s->contrast < 0.0 || s->contrast > 200.0 ||
        s->gamma < 0.10 || s->gamma > 3.00 ||
        s->red < 0.0 || s->red > 200.0 ||
        s->green < 0.0 || s->green > 200.0 ||
        s->blue < 0.0 || s->blue > 200.0) return -1;
    return 0;
}

static uint16_t lut_value(double x, double gain, const struct settings *s) {
    double v = (x - 0.5) * (s->contrast / 100.0) + 0.5 + (s->brightness / 100.0);
    v = clamp01(v);
    v = pow(v, 1.0 / s->gamma);
    v = clamp01(v * (gain / 100.0));
    return (uint16_t)lrint(v * 65535.0);
}

static void fill_lut(uint16_t *r, uint16_t *g, uint16_t *b,
                     unsigned int size, const struct settings *s) {
    if (size < 2) return;
    for (unsigned int i = 0; i < size; ++i) {
        double x = (double)i / (double)(size - 1);
        r[i] = lut_value(x, s->red, s);
        g[i] = lut_value(x, s->green, s);
        b[i] = lut_value(x, s->blue, s);
    }
}

static int is_wayland_session(void) {
    const char *type = getenv("XDG_SESSION_TYPE");
    return (type && strcmp(type, "wayland") == 0) || getenv("WAYLAND_DISPLAY") != NULL;
}

static int x11_status(void) {
    Display *dpy = XOpenDisplay(NULL);
    if (!dpy) {
        fprintf(stderr, "Cannot open the X display. Is this an X11 session?\n");
        return 1;
    }
    Window root = DefaultRootWindow(dpy);
    XRRScreenResources *res = XRRGetScreenResourcesCurrent(dpy, root);
    if (!res) {
        fprintf(stderr, "XRandR could not read screen resources.\n");
        XCloseDisplay(dpy);
        return 1;
    }
    int active = 0;
    for (int i = 0; i < res->ncrtc; ++i) {
        XRRCrtcInfo *ci = XRRGetCrtcInfo(dpy, res, res->crtcs[i]);
        if (!ci) continue;
        if (ci->mode != None) {
            int size = XRRGetCrtcGammaSize(dpy, res->crtcs[i]);
            printf("X11 CRTC %lu: active, gamma LUT size %d, outputs:",
                   (unsigned long)res->crtcs[i], size);
            for (int j = 0; j < ci->noutput; ++j) {
                XRROutputInfo *oi = XRRGetOutputInfo(dpy, res, ci->outputs[j]);
                if (oi) {
                    printf(" %.*s", oi->nameLen, oi->name);
                    XRRFreeOutputInfo(oi);
                }
            }
            printf("\n");
            ++active;
        }
        XRRFreeCrtcInfo(ci);
    }
    printf("Active X11 CRTCs: %d\n", active);
    XRRFreeScreenResources(res);
    XCloseDisplay(dpy);
    return active ? 0 : 1;
}

static int apply_x11(const struct settings *s, const char *target_output) {
    Display *dpy = XOpenDisplay(NULL);
    if (!dpy) {
        fprintf(stderr, "Cannot open X display. Use an X11 session or the explicit kms backend.\n");
        return 1;
    }
    Window root = DefaultRootWindow(dpy);
    XRRScreenResources *res = XRRGetScreenResourcesCurrent(dpy, root);
    if (!res) {
        fprintf(stderr, "XRandR could not read screen resources.\n");
        XCloseDisplay(dpy);
        return 1;
    }

    int applied = 0;
    int failed = 0;
    XErrorHandler previous_handler = XSetErrorHandler(x11_error_handler);
    for (int i = 0; i < res->ncrtc; ++i) {
        RRCrtc crtc_id = res->crtcs[i];
        XRRCrtcInfo *ci = XRRGetCrtcInfo(dpy, res, crtc_id);
        if (!ci) continue;
        if (ci->mode == None) {
            XRRFreeCrtcInfo(ci);
            continue;
        }
        if (target_output) {
            int matched = 0;
            int connected_outputs = 0;
            for (int j = 0; j < ci->noutput; ++j) {
                XRROutputInfo *oi = XRRGetOutputInfo(dpy, res, ci->outputs[j]);
                if (!oi) continue;
                if (oi->connection == RR_Connected) {
                    ++connected_outputs;
                    if (oi->name && oi->nameLen >= 0 &&
                        strlen(target_output) == (size_t)oi->nameLen &&
                        memcmp(target_output, oi->name, (size_t)oi->nameLen) == 0)
                        matched = 1;
                }
                XRRFreeOutputInfo(oi);
            }
            if (!matched) {
                XRRFreeCrtcInfo(ci);
                continue;
            }
            if (connected_outputs > 1) {
                fprintf(stderr, "Output '%s' shares a CRTC with another connected output; per-display gamma changes are refused.\n",
                        target_output);
                ++failed;
                XRRFreeCrtcInfo(ci);
                continue;
            }
        }
        int size = XRRGetCrtcGammaSize(dpy, crtc_id);
        if (size < 2) {
            fprintf(stderr, "CRTC %lu has no usable gamma LUT.\n", (unsigned long)crtc_id);
            ++failed;
            XRRFreeCrtcInfo(ci);
            continue;
        }
        XRRCrtcGamma *gamma = XRRAllocGamma(size);
        if (!gamma) {
            fprintf(stderr, "Could not allocate gamma LUT for CRTC %lu.\n", (unsigned long)crtc_id);
            ++failed;
            XRRFreeCrtcInfo(ci);
            continue;
        }
        fill_lut(gamma->red, gamma->green, gamma->blue, (unsigned int)size, s);
        x11_error_code = 0;
        XRRSetCrtcGamma(dpy, crtc_id, gamma);
        XSync(dpy, False);
        XRRFreeGamma(gamma);
        if (x11_error_code) {
            fprintf(stderr, "X11 rejected gamma LUT for CRTC %lu (X error %d).\n",
                    (unsigned long)crtc_id, x11_error_code);
            ++failed;
        } else {
            printf("Applied gamma LUT to X11 CRTC %lu (%d entries).\n",
                   (unsigned long)crtc_id, size);
            ++applied;
        }
        XRRFreeCrtcInfo(ci);
    }

    XSetErrorHandler(previous_handler);
    XRRFreeScreenResources(res);
    XCloseDisplay(dpy);
    if (!applied || failed) {
        fprintf(stderr, "X11 result: %d applied, %d failed.\n", applied, failed);
        return 1;
    }
    return 0;
}

static int intel_vendor(int card_index) {
    char path[128];
    char vendor[32] = {0};
    snprintf(path, sizeof(path), "/sys/class/drm/card%d/device/vendor", card_index);
    FILE *f = fopen(path, "r");
    if (!f) return 0;
    int ok = fscanf(f, "%31s", vendor) == 1 && strcmp(vendor, "0x8086") == 0;
    fclose(f);
    return ok;
}

static int kms_scan_or_apply(const struct settings *s, int do_apply) {
    glob_t matches;
    memset(&matches, 0, sizeof(matches));
    int gr = glob("/dev/dri/card[0-9]*", 0, NULL, &matches);
    if (gr != 0) {
        fprintf(stderr, "No /dev/dri/card* devices found.\n");
        globfree(&matches);
        return 1;
    }

    int intel_cards = 0;
    int active = 0;
    int applied = 0;
    int failed = 0;
    for (size_t i = 0; i < matches.gl_pathc; ++i) {
        const char *base = strrchr(matches.gl_pathv[i], '/');
        base = base ? base + 1 : matches.gl_pathv[i];
        int card_index = -1;
        char extra;
        if (sscanf(base, "card%d%c", &card_index, &extra) != 1 || card_index < 0)
            continue;
        if (!intel_vendor(card_index)) continue;
        ++intel_cards;

        int fd = open(matches.gl_pathv[i], O_RDWR | O_CLOEXEC);
        if (fd < 0) {
            fprintf(stderr, "Cannot open %s: %s\n", matches.gl_pathv[i], strerror(errno));
            ++failed;
            continue;
        }
        int can_write = 1;
        int acquired_master = 0;
        if (do_apply && drmIsMaster(fd) != 1) {
            if (drmSetMaster(fd) == 0) {
                acquired_master = 1;
            } else {
                fprintf(stderr, "Cannot acquire DRM master on %s: %s\n",
                        matches.gl_pathv[i], strerror(errno));
                fprintf(stderr, "The active display server/compositor probably owns this GPU.\n");
                ++failed;
                can_write = 0;
            }
        }
        drmModeRes *resources = drmModeGetResources(fd);
        if (!resources) {
            fprintf(stderr, "Cannot query %s: %s\n", matches.gl_pathv[i], strerror(errno));
            if (acquired_master) drmDropMaster(fd);
            close(fd);
            ++failed;
            continue;
        }
        printf("Intel DRM device: %s\n", matches.gl_pathv[i]);
        for (int c = 0; c < resources->count_crtcs; ++c) {
            drmModeCrtc *crtc = drmModeGetCrtc(fd, resources->crtcs[c]);
            if (!crtc) continue;
            if (crtc->mode_valid && crtc->gamma_size >= 2) {
                ++active;
                printf("  CRTC %u: active, gamma LUT size %u\n",
                       crtc->crtc_id, crtc->gamma_size);
                if (do_apply && can_write) {
                    unsigned int n = crtc->gamma_size;
                    uint16_t *r = calloc(n, sizeof(uint16_t));
                    uint16_t *g = calloc(n, sizeof(uint16_t));
                    uint16_t *b = calloc(n, sizeof(uint16_t));
                    if (!r || !g || !b) {
                        fprintf(stderr, "Out of memory allocating CRTC %u LUT.\n", crtc->crtc_id);
                        ++failed;
                    } else {
                        fill_lut(r, g, b, n, s);
                        if (drmModeCrtcSetGamma(fd, crtc->crtc_id, n, r, g, b) == 0) {
                            printf("  Applied directly through DRM/KMS to CRTC %u.\n", crtc->crtc_id);
                            ++applied;
                        } else {
                            fprintf(stderr, "  DRM/KMS write failed for CRTC %u: %s\n",
                                    crtc->crtc_id, strerror(errno));
                            ++failed;
                        }
                    }
                    free(r); free(g); free(b);
                }
            }
            drmModeFreeCrtc(crtc);
        }
        drmModeFreeResources(resources);
        if (acquired_master) drmDropMaster(fd);
        close(fd);
    }
    globfree(&matches);

    if (!intel_cards) {
        fprintf(stderr, "No Intel DRM card (PCI vendor 0x8086) was found.\n");
        return 1;
    }
    if (!active) {
        fprintf(stderr, "Intel DRM card found, but no active CRTC with a legacy gamma LUT was found.\n");
        return 1;
    }
    if (do_apply && (failed || !applied)) {
        fprintf(stderr, "Direct KMS result: %d applied, %d failed. A compositor may own DRM master.\n",
                applied, failed);
        fprintf(stderr, "On a normal desktop, use the x11 backend; direct KMS generally requires DRM-master access.\n");
        return 1;
    }
    return 0;
}

static int choose_backend(const char *requested) {
    if (strcmp(requested, "x11") == 0) return 1;
    if (strcmp(requested, "kms") == 0) return 2;
    if (strcmp(requested, "auto") != 0) {
        fprintf(stderr, "Unknown backend '%s' (use auto, x11, or kms).\n", requested);
        return -1;
    }
    if (is_wayland_session()) {
        fprintf(stderr, "Wayland session detected. There is no universal compositor-independent gamma control.\n");
        fprintf(stderr, "Use the compositor's color controls, log into X11, or use direct KMS only when no compositor owns DRM master.\n");
        return -1;
    }
    if (getenv("DISPLAY") && *getenv("DISPLAY")) return 1;
    return 2;
}

int main(int argc, char **argv) {
    if (argc < 3) {
        fprintf(stderr, "Usage: helper status BACKEND | apply BACKEND BRIGHTNESS CONTRAST GAMMA RED GREEN BLUE | reset BACKEND\n");
        return 2;
    }
    const char *command = argv[1];
    const char *backend_name = argv[2];
    int backend = choose_backend(backend_name);

    if (strcmp(command, "status") == 0) {
        if (backend == 1) return x11_status();
        if (backend == 2) return kms_scan_or_apply(NULL, 0);
        if (backend == -1 && strcmp(backend_name, "auto") == 0 && is_wayland_session())
            return kms_scan_or_apply(NULL, 0);
        return 2;
    }

    struct settings s = {0.0, 100.0, 1.0, 100.0, 100.0, 100.0};
    const char *target_output = NULL;
    if (strcmp(command, "apply") == 0) {
        if (argc != 9 && argc != 10) {
            fprintf(stderr, "Usage: apply BACKEND BRIGHTNESS CONTRAST GAMMA RED GREEN BLUE [OUTPUT]\n");
            return 2;
        }
        if (argc == 10) {
            target_output = argv[9];
            if (!target_output || !*target_output) return 2;
            for (const char *p = target_output; *p; ++p) {
                if (!( (*p >= 'A' && *p <= 'Z') || (*p >= 'a' && *p <= 'z') ||
                       (*p >= '0' && *p <= '9') || *p == '.' || *p == '_' ||
                       *p == ':' || *p == '-' )) {
                    fprintf(stderr, "Invalid XRandR output name.\n");
                    return 2;
                }
            }
        }
        if (parse_settings(6, argv + 3, &s)) {
            fprintf(stderr, "Invalid settings. Expected: BRIGHTNESS CONTRAST GAMMA RED GREEN BLUE within documented ranges.\n");
            return 2;
        }
    } else if (strcmp(command, "reset") != 0 || argc != 3) {
        fprintf(stderr, "Unknown or invalid helper command '%s'.\n", command);
        return 2;
    }

    if (backend == -1) return 2;
    if (target_output && backend != 1) {
        fprintf(stderr, "Per-output gamma control requires an active X11/XRandR session.\n");
        return 2;
    }
    if (backend == 1) return apply_x11(&s, target_output);
    if (backend == 2 && !target_output) return kms_scan_or_apply(&s, 1);
    return 2;
}
C_SOURCE
}

build_helper() {
  info "Preparing the FLASH display helper build..."
  install_dependencies
  info "Generating the XRandR and DRM/KMS helper source..."
  write_helper_source
  local tmpbin
  tmpbin="$(mktemp "$BIN_DIR/.${APP}-helper.XXXXXX")"
  info "Compiling X11 RandR and direct DRM/KMS helper..."
  # shellcheck disable=SC2046
  if ! cc -O2 -Wall -Wextra -Wpedantic \
      $(pkg-config --cflags xrandr x11 libdrm) \
      "$CONFIG_DIR/helper.c" -o "$tmpbin" \
      $(pkg-config --libs xrandr x11 libdrm) -lm; then
    rm -f "$tmpbin"
    die "Compilation failed. Check the development package installation and compiler output."
  fi
  chmod 0755 "$tmpbin"
  mv -f "$tmpbin" "$HELPER"
  info "Helper compiled: $HELPER"
}

ensure_helper() {
  [[ -x "$HELPER" ]] || build_helper
}

load_config() {
  BRIGHTNESS=0; CONTRAST=100; GAMMA=1.00; RED=100; GREEN=100; BLUE=100
  [[ -f "$CONFIG_FILE" ]] || return 0
  local key value
  while IFS='=' read -r key value; do
    case "$key" in
      BRIGHTNESS) BRIGHTNESS="$value" ;;
      CONTRAST) CONTRAST="$value" ;;
      GAMMA) GAMMA="$value" ;;
      RED) RED="$value" ;;
      GREEN) GREEN="$value" ;;
      BLUE) BLUE="$value" ;;
    esac
  done < "$CONFIG_FILE"
}

save_config() {
  mkdir -p "$CONFIG_DIR"
  umask 077
  cat > "$CONFIG_FILE" <<EOF
BRIGHTNESS=$BRIGHTNESS
CONTRAST=$CONTRAST
GAMMA=$GAMMA
RED=$RED
GREEN=$GREEN
BLUE=$BLUE
EOF
  chmod 0600 "$CONFIG_FILE"
}

save_output_config() {
  [[ "$TARGET_OUTPUT" =~ ^[A-Za-z0-9._:-]+$ ]] || die "A valid XRandR output must be selected for a per-display color profile."
  mkdir -p "$OUTPUT_CONFIG_DIR"
  local tmp
  tmp="$(mktemp "$OUTPUT_CONFIG_DIR/.${TARGET_OUTPUT}.XXXXXX")"
  umask 077
  cat > "$tmp" <<EOF
BRIGHTNESS=$BRIGHTNESS
CONTRAST=$CONTRAST
GAMMA=$GAMMA
RED=$RED
GREEN=$GREEN
BLUE=$BLUE
EOF
  chmod 0600 "$tmp"
  mv -f -- "$tmp" "$OUTPUT_CONFIG_DIR/$TARGET_OUTPUT.conf"
}


valid_custom_timing_vector() {
  local timing_csv="$1"
  local -a values=()
  [[ "$timing_csv" =~ ^[0-9]+(,[0-9]+){7}$ ]] || return 1
  IFS=',' read -r -a values <<< "$timing_csv"
  (( ${#values[@]} == 8 )) || return 1
  local index value
  for index in "${!values[@]}"; do
    value=$((10#${values[index]}))
    (( value >= 1 && value <= 65535 )) || return 1
    values[index]="$value"
  done
  local hd hs he ht vd vs ve vt
  hd="${values[0]}"; hs="${values[1]}"; he="${values[2]}"; ht="${values[3]}"
  vd="${values[4]}"; vs="${values[5]}"; ve="${values[6]}"; vt="${values[7]}"
  (( hd >= 320 && hd <= 16384 && vd >= 240 && vd <= 8640 )) || return 1
  (( hd < hs && hs < he && he < ht )) || return 1
  (( vd < vs && vs < ve && ve < vt )) || return 1
  return 0
}

xrandr_output_has_mode() {
  local target_output="$1" target_mode="$2" query_text="$3"
  local line first second rest in_target=0
  while IFS= read -r line; do
    first=""; second=""; rest=""
    read -r first second rest <<< "$line" || true
    if [[ "$second" == "connected" || "$second" == "disconnected" ]]; then
      [[ "$first" == "$target_output" && "$second" == "connected" ]] && in_target=1 || in_target=0
      continue
    fi
    if (( in_target )) && [[ "$first" == "$target_mode" ]]; then
      return 0
    fi
  done <<< "$query_text"
  return 1
}

cleanup_saved_custom_mode() {
  local output="$1" mode_name="$2" created="$3" attached="$4"
  if [[ "$attached" == 1 ]]; then
    xrandr --output "$output" --delmode "$mode_name" >/dev/null 2>&1 || true
  fi
  if [[ "$created" == 1 ]]; then
    xrandr --rmmode "$mode_name" >/dev/null 2>&1 || true
  fi
}

prepare_saved_custom_mode() {
  local output="$1" mode_name="$2" clock="$3" timings_csv="$4" flags_csv="$5"
  local query verbose first second rest flag saved_rate="${6:-}" actual_rate
  local -a timing_values=() flags=()
  local created=0 attached=0

  [[ "$output" =~ ^[A-Za-z0-9._:-]{1,64}$ ]] || { warn "Saved custom mode output name is invalid."; return 1; }
  [[ "$mode_name" =~ ^FLASH_[A-Za-z0-9._+-]{1,64}$ ]] || { warn "Saved custom mode identity is invalid."; return 1; }
  [[ "$clock" =~ ^[0-9]+([.][0-9]+)?$ ]] || { warn "Saved custom modeline clock is invalid."; return 1; }
  awk -v v="$clock" 'BEGIN { exit !(v >= 1 && v <= 2000) }' || { warn "Saved custom modeline clock is outside the supported range."; return 1; }
  valid_custom_timing_vector "$timings_csv" || { warn "Saved custom modeline timing vector is invalid or out of range."; return 1; }
  IFS=',' read -r -a timing_values <<< "$timings_csv"
  if [[ -n "$saved_rate" ]]; then
    [[ "$saved_rate" =~ ^[0-9]+([.][0-9]+)?$ ]] || { warn "Saved custom refresh rate is invalid."; return 1; }
    actual_rate="$(awk -v c="$clock" -v h="${timing_values[3]}" -v v="${timing_values[7]}" 'BEGIN { if (h > 0 && v > 0) printf "%.4f", c * 1000000 / (h * v); else print "0" }')"
    awk -v a="$actual_rate" -v r="$saved_rate" 'BEGIN { d=a-r; if (d<0) d=-d; m=r*0.02; if (m<1) m=1; exit !(a>0 && d<=m) }' || { warn "Saved custom modeline refresh does not match the saved profile."; return 1; }
  fi
  if [[ -n "$flags_csv" ]]; then
    [[ "$flags_csv" =~ ^[A-Za-z+-]+(,[A-Za-z+-]+)*$ ]] || { warn "Saved custom modeline flags are invalid."; return 1; }
    IFS=',' read -r -a flags <<< "$flags_csv"
    for flag in "${flags[@]}"; do
      case "${flag,,}" in
        -hsync|+hsync|-vsync|+vsync|interlace|doublescan) ;;
        *) warn "Unsupported saved custom modeline flag: $flag"; return 1 ;;
      esac
    done
  fi

  query="$(xrandr --query 2>/dev/null)" || { warn "XRandR query failed while restoring the saved custom mode."; return 1; }
  if ! printf '%s\n' "$query" | grep -Eq "^$output connected([[:space:]]|$)"; then
    warn "Saved display '$output' is not connected; custom mode restoration skipped."
    return 1
  fi

  if xrandr --newmode "$mode_name" "$clock" "${timing_values[@]}" "${flags[@]}" >/dev/null 2>&1; then
    created=1
  else
    verbose="$(xrandr --verbose 2>/dev/null || true)"
    if ! grep -Fq -- "$mode_name" <<< "$verbose"; then
      warn "XRandR rejected saved custom mode '$mode_name'."
      return 1
    fi
  fi

  if ! xrandr_output_has_mode "$output" "$mode_name" "$query"; then
    if xrandr --addmode "$output" "$mode_name" >/dev/null 2>&1; then
      attached=1
    else
      warn "Could not attach saved custom mode '$mode_name' to $output."
      cleanup_saved_custom_mode "$output" "$mode_name" "$created" 0
      return 1
    fi
  fi

  SAVED_CUSTOM_CREATED="$created"
  SAVED_CUSTOM_ATTACHED="$attached"
  return 0
}

apply_saved_display_profile() {
  local profile_file="$1"
  [[ -f "$profile_file" ]] || return 0
  if [[ "${XDG_SESSION_TYPE:-}" == "wayland" || -z "${DISPLAY:-}" ]]; then
    warn "Skipping saved XRandR display mode: no usable X11 desktop session is active."
    return 0
  fi
  command -v xrandr >/dev/null 2>&1 || { warn "xrandr is unavailable; saved display mode was not restored."; return 0; }

  local output="" mode="" rate="" rotation="normal" scale="1.0x1.0" colorspace="Default"
  local custom_name="" custom_clock="" custom_timings="" custom_flags=""
  local key value current_rotation="" verbose=""
  while IFS='=' read -r key value; do
    case "$key" in
      OUTPUT) output="$value" ;;
      MODE) mode="$value" ;;
      RATE) rate="$value" ;;
      ROTATION) rotation="$value" ;;
      SCALE) scale="$value" ;;
      COLORSPACE) colorspace="$value" ;;
      CUSTOM_NAME) custom_name="$value" ;;
      CUSTOM_CLOCK) custom_clock="$value" ;;
      CUSTOM_TIMINGS) custom_timings="$value" ;;
      CUSTOM_FLAGS) custom_flags="$value" ;;
    esac
  done < "$profile_file"

  [[ "$output" =~ ^[A-Za-z0-9._:-]{1,64}$ ]] || { warn "Saved display output name is invalid."; return 0; }
  [[ "$mode" =~ ^[0-9]{2,5}x[0-9]{2,5}$ ]] || { warn "Saved display mode is invalid."; return 0; }
  [[ -z "$rate" || "$rate" =~ ^[0-9]+([.][0-9]+)?$ ]] || { warn "Saved refresh rate is invalid."; return 0; }
  [[ "$rotation" == normal || "$rotation" == left || "$rotation" == right || "$rotation" == inverted ]] || { warn "Saved display rotation is invalid."; return 0; }
  [[ "$scale" =~ ^[0-9]+([.][0-9]+)?x[0-9]+([.][0-9]+)?$ ]] || { warn "Saved display scale is invalid."; return 0; }
  [[ "$colorspace" =~ ^[A-Za-z0-9_-]+$ ]] || { warn "Saved display colorspace is invalid."; return 0; }

  local query
  query="$(xrandr --query 2>/dev/null)" || { warn "XRandR query failed while restoring $output."; return 0; }
  if ! grep -Eq "^$output connected([[:space:]]|$)" <<<"$query"; then
    warn "Saved display '$output' is not currently connected; skipping display restoration."
    return 0
  fi

  local created=0 attached=0 target_mode="$mode"
  if [[ -n "$custom_name" ]]; then
    if ! prepare_saved_custom_mode "$output" "$custom_name" "$custom_clock" "$custom_timings" "$custom_flags" "$rate"; then
      warn "Saved custom timing could not be recreated; leaving the current display mode unchanged."
      return 0
    fi
    created="$SAVED_CUSTOM_CREATED"
    attached="$SAVED_CUSTOM_ATTACHED"
    target_mode="$custom_name"
  fi

  # Determine whether the requested rotation differs from the active one.
  # xrandr --verbose reports the current rotation for each output.
  verbose="$(xrandr --verbose --query 2>/dev/null || true)"
  current_rotation="$(
    awk -v target="$output" '
      $1 == target && $2 == "connected" {
        for (i = 1; i < NF; i++) {
          if ($i ~ /^\(0x[[:xdigit:]]+\)$/ && $(i + 1) ~ /^(normal|left|right|inverted)$/) {
            print $(i + 1)
            exit
          }
        }
        exit
      }
    ' <<<"$verbose"
  )"

  local -a mode_args=(xrandr --output "$output" --mode "$target_mode")
  [[ -z "$rate" ]] || mode_args+=(--rate "$rate")
  [[ -z "$current_rotation" || "$current_rotation" == "$rotation" ]] || mode_args+=(--rotate "$rotation")

  local -a mode_dryrun=(xrandr --dryrun "${mode_args[@]:1}")
  if ! "${mode_dryrun[@]}" >/dev/null 2>&1; then
    warn "XRandR mode/refresh preflight rejected the saved profile for $output. No mode change was made."
    [[ -z "$custom_name" ]] || cleanup_saved_custom_mode "$output" "$custom_name" "$created" "$attached"
    return 0
  fi
  if ! "${mode_args[@]}"; then
    warn "XRandR rejected the saved mode/refresh for $output. The output's current mode was left for manual recovery."
    [[ -z "$custom_name" ]] || cleanup_saved_custom_mode "$output" "$custom_name" "$created" "$attached"
    return 0
  fi

  # Apply a non-identity transform as a separate RandR operation. Sending
  # --scale 1x1 with every mode switch needlessly reprograms the CRTC and can
  # trigger Configure crtc failures even when the requested timing is valid.
  if [[ "$scale" != "1x1" && "$scale" != "1.0x1.0" ]]; then
    local -a scale_args=(xrandr --output "$output" --scale "$scale")
    local -a scale_dryrun=(xrandr --dryrun "${scale_args[@]:1}")
    if ! "${scale_dryrun[@]}" >/dev/null 2>&1; then
      warn "XRandR rejected the saved desktop transform for $output; the saved resolution remains applied."
    elif ! "${scale_args[@]}"; then
      warn "XRandR could not apply the saved desktop transform for $output; the saved resolution remains applied."
    fi
  fi

  if [[ "$colorspace" != "Default" ]]; then
    if ! xrandr --output "$output" --set Colorspace "$colorspace"; then
      warn "XRandR could not restore the saved Colorspace property for $output."
    fi
  fi
  (( QUIET )) || info "Restored saved display mode for $output."
}


remove_saved_layout_output() {
  local output="$1"
  local layout_file="$CONFIG_DIR/display-layout.json"
  [[ -f "$layout_file" ]] || return 0
  command -v python3 >/dev/null 2>&1 || { warn "Python is unavailable; saved layout entry for $output was kept."; return 1; }
  python3 - "$layout_file" "$output" <<'PY'
import json
import os
import re
import stat
import tempfile
import sys

path, output = sys.argv[1:3]
try:
    st = os.lstat(path)
    if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or stat.S_IMODE(st.st_mode) & 0o077:
        raise ValueError("unsafe display layout file")
    if not re.fullmatch(r"[A-Za-z0-9._:-]{1,64}", output):
        raise ValueError("invalid output identity")
    with open(path, "r", encoding="utf-8") as stream:
        data = json.load(stream)
    if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(data.get("outputs"), dict):
        raise ValueError("invalid display layout profile")
    data["outputs"].pop(output, None)
    if not data["outputs"]:
        os.unlink(path)
    else:
        fd, temporary = tempfile.mkstemp(prefix=".display-layout-reset.", dir=os.path.dirname(path))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(data, stream, indent=2)
                stream.write("\n")
            os.chmod(temporary, 0o600)
            os.replace(temporary, path)
        except Exception:
            try:
                os.unlink(temporary)
            except OSError:
                pass
            raise
except (OSError, ValueError, TypeError, json.JSONDecodeError):
    raise SystemExit(1)
PY
}

restore_saved_display_layout() {
  local layout_file="$CONFIG_DIR/display-layout.json"
  [[ -f "$layout_file" ]] || return 0
  command -v python3 >/dev/null 2>&1 || { warn "Python is unavailable; saved multi-display layout was not restored."; return 0; }

  # Treat this file as data only: require a private, user-owned regular file,
  # validate all connector names/coordinates, and emit a whitespace-safe allowlist.
  local rows=""
  rows="$(python3 - "$layout_file" 2>/dev/null <<'PY'
import json
import os
import re
import stat
import sys

path = sys.argv[1]
try:
    st = os.lstat(path)
    if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or stat.S_IMODE(st.st_mode) & 0o077:
        raise ValueError("unsafe display layout file ownership or permissions")
    with open(path, "r", encoding="utf-8") as stream:
        data = json.load(stream)
    if not isinstance(data, dict) or data.get("version") != 1:
        raise ValueError("unsupported display layout profile")
    outputs = data.get("outputs")
    if not isinstance(outputs, dict) or not 1 <= len(outputs) <= 16:
        raise ValueError("invalid display output list")
    primary_count = 0
    for name, value in outputs.items():
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9._:-]{1,64}", name):
            raise ValueError("invalid output identity")
        if not isinstance(value, dict):
            raise ValueError("invalid output record")
        x, y = value.get("x"), value.get("y")
        primary = value.get("primary", False)
        if any(isinstance(v, bool) or not isinstance(v, int) or not -32768 <= v <= 32768 for v in (x, y)):
            raise ValueError("invalid output coordinates")
        if not isinstance(primary, bool):
            raise ValueError("invalid primary marker")
        primary_count += int(primary)
        print(f"{name} {x} {y} {1 if primary else 0}")
    if primary_count > 1:
        raise ValueError("multiple primary outputs were specified")
except (OSError, ValueError, TypeError, json.JSONDecodeError):
    raise SystemExit(1)
PY
)" || { warn "Saved multi-display layout is invalid or has unsafe permissions; no layout changes were made."; return 0; }
  [[ -n "$rows" ]] || return 0

  local output x y primary primary_output="" query
  local connected=0
  local -a args=(xrandr)
  query="$(xrandr --query 2>/dev/null)" || { warn "XRandR query failed; saved multi-display layout was not restored."; return 0; }
  while read -r output x y primary; do
    [[ "$output" =~ ^[A-Za-z0-9._:-]{1,64}$ ]] || continue
    [[ "$x" =~ ^-?[0-9]+$ && "$y" =~ ^-?[0-9]+$ ]] || continue
    if ! grep -Fq -- "$output connected" <<<"$query"; then
      warn "Saved layout output $output is not connected; skipping its position."
      continue
    fi
    args+=(--output "$output" --pos "${x}x${y}")
    ((connected += 1))
    [[ "$primary" == 1 ]] && primary_output="$output"
  done <<<"$rows"
  (( connected > 0 )) || return 0

  local -a dryrun=(xrandr --dryrun "${args[@]:1}")
  if ! "${dryrun[@]}" >/dev/null 2>&1; then
    warn "XRandR rejected the saved multi-display layout preflight; saved display modes remain applied."
    return 0
  fi
  if ! "${args[@]}"; then
    warn "XRandR could not apply the saved multi-display positions; saved display modes remain applied."
    return 0
  fi

  if [[ -n "$primary_output" ]]; then
    if ! xrandr --output "$primary_output" --primary; then
      warn "XRandR could not restore $primary_output as the primary output."
    fi
  fi
  (( QUIET )) || info "Restored saved multi-display positions and primary output."
}


apply_saved_display() {
  if [[ "${XDG_SESSION_TYPE:-}" == "wayland" || -z "${DISPLAY:-}" ]]; then
    warn "Skipping saved XRandR display modes: no usable X11 desktop session is active."
    return 0
  fi
  command -v xrandr >/dev/null 2>&1 || { warn "xrandr is unavailable; saved display modes were not restored."; return 0; }

  local profile found=0 legacy_output=""
  for profile in "$DISPLAY_MODE_CONFIG_DIR"/*.conf; do
    [[ -f "$profile" ]] || continue
    found=1
    apply_saved_display_profile "$profile"
  done

  # Compatibility with the former single-monitor display.conf format.
  if [[ -f "$DISPLAY_CONFIG" ]]; then
    legacy_output="$(sed -n 's/^OUTPUT=//p' "$DISPLAY_CONFIG" | head -n 1)"
    if [[ "$legacy_output" =~ ^[A-Za-z0-9._:-]{1,64}$ && ! -f "$DISPLAY_MODE_CONFIG_DIR/$legacy_output.conf" ]]; then
      apply_saved_display_profile "$DISPLAY_CONFIG"
    elif (( ! found )); then
      apply_saved_display_profile "$DISPLAY_CONFIG"
    fi
  fi
  restore_saved_display_layout
  apply_saved_connector_properties
}

connector_property_slug() {
  case "$1" in
    "scaling mode") printf '%s' "scaling-mode" ;;
    "max bpc") printf '%s' "max-bpc" ;;
    "Broadcast RGB") printf '%s' "broadcast-rgb" ;;
    "Colorspace") printf '%s' "colorspace" ;;
    *) return 1 ;;
  esac
}

save_connector_property_config() {
  local output="$1" property="$2" value="$3" slug tmp
  [[ "$output" =~ ^[A-Za-z0-9._:-]{1,64}$ ]] || die "Invalid connector output name."
  slug="$(connector_property_slug "$property")" || die "Connector property is not supported for persistent restore."
  [[ "$value" =~ ^[A-Za-z0-9._:+\ -]{1,64}$ ]] || die "Invalid connector property value."
  case "$property" in
    "scaling mode")
      [[ "$value" == "Full" || "$value" == "Full aspect" || "$value" == "Center" || "$value" == "None" ]] ||
        die "Unsupported saved GPU scaling mode."
      ;;
    "max bpc")
      [[ "$value" =~ ^[0-9]{1,2}$ ]] || die "Saved max bpc must be an integer."
      awk -v v="$value" 'BEGIN { exit !(v >= 6 && v <= 32) }' || die "Saved max bpc is outside the safe range 6–32."
      ;;
    "Broadcast RGB")
      [[ "$value" == "Automatic" || "$value" == "Full" || "$value" == "Limited 16:235" ]] ||
        die "Unsupported saved Broadcast RGB mode."
      ;;
    "Colorspace")
      [[ "$value" != *" "* ]] || die "Saved Colorspace identifiers cannot contain spaces."
      ;;
  esac
  mkdir -p "$CONNECTOR_PROPERTY_CONFIG_DIR"
  umask 077
  tmp="$(mktemp "$CONNECTOR_PROPERTY_CONFIG_DIR/.$output-$slug.XXXXXX")"
  cat > "$tmp" <<EOF
OUTPUT=$output
PROPERTY=$property
VALUE=$value
EOF
  chmod 0600 "$tmp"
  mv -f -- "$tmp" "$CONNECTOR_PROPERTY_CONFIG_DIR/$output-$slug.conf"
  info "Saved $property=$value for $output; it will be restored after the X11 display mode at login."
}

read_xrandr_connector_property() {
  local output="$1" property="$2"
  xrandr --prop 2>/dev/null | awk -v output="$output" -v property="$property" '
    index($0, output " connected") == 1 { in_output=1; next }
    in_output && $0 !~ /^[[:space:]]/ { in_output=0 }
    in_output {
      line=$0
      sub(/^[[:space:]]+/, "", line)
      prefix=property ":"
      if (substr(line, 1, length(prefix)) == prefix) {
        sub(/^[^:]*:[[:space:]]*/, "", line)
        print line
        exit
      }
    }
  '
}

apply_saved_connector_property_profile() {
  local profile_file="$1" output="" property="" value="" key current
  [[ -f "$profile_file" && ! -L "$profile_file" ]] || return 0
  while IFS='=' read -r key value; do
    case "$key" in
      OUTPUT) output="$value" ;;
      PROPERTY) property="$value" ;;
      VALUE) value="$value" ;;
    esac
  done < "$profile_file"
  [[ "$output" =~ ^[A-Za-z0-9._:-]{1,64}$ ]] || { warn "Saved connector property has an invalid output name."; return 0; }
  connector_property_slug "$property" >/dev/null 2>&1 || { warn "Unknown saved connector property; skipping."; return 0; }
  [[ "$value" =~ ^[A-Za-z0-9._:+\ -]{1,64}$ ]] || { warn "Invalid saved connector value; skipping."; return 0; }

  if ! xrandr --query 2>/dev/null | grep -Eq "^$output connected([[:space:]]|$)"; then
    warn "Saved connector '$output' is not currently connected; property restoration skipped."
    return 0
  fi
  local previous
  current="$(read_xrandr_connector_property "$output" "$property")"
  [[ -n "$current" ]] || { warn "Saved connector property $property is not exposed on $output; skipping."; return 0; }
  [[ "$current" == "$value" ]] && return 0
  previous="$current"
  if ! xrandr --output "$output" --set "$property" "$value" >/dev/null 2>&1; then
    xrandr --output "$output" --set "$property" "$previous" >/dev/null 2>&1 || true
    warn "Driver rejected saved $property=$value on $output; previous value restoration was attempted."
    return 0
  fi
  current="$(read_xrandr_connector_property "$output" "$property")"
  if [[ "$current" != "$value" ]]; then
    xrandr --output "$output" --set "$property" "$previous" >/dev/null 2>&1 || true
    warn "Saved $property on $output failed read-back verification; previous value restoration was attempted."
    return 0
  fi
  (( QUIET )) || info "Restored $property=$value for $output."
}

apply_saved_connector_properties() {
  local profile
  for profile in "$CONNECTOR_PROPERTY_CONFIG_DIR"/*.conf; do
    [[ -f "$profile" ]] || continue
    apply_saved_connector_property_profile "$profile"
  done
}

save_display_config() {
  local output="$1" mode="$2" rate="$3" rotation="$4" scale="$5" colorspace="$6"
  local custom_name="${7:-}" custom_clock="${8:-}" custom_timings="${9:-}" custom_flags="${10:-}"
  [[ "$output" =~ ^[A-Za-z0-9._:-]{1,64}$ ]] || die "Invalid display output name."
  [[ "$mode" =~ ^[0-9]{2,5}x[0-9]{2,5}$ ]] || die "Invalid display resolution."
  [[ -z "$rate" || "$rate" =~ ^[0-9]+([.][0-9]+)?$ ]] || die "Invalid refresh rate."
  [[ "$rotation" == normal || "$rotation" == left || "$rotation" == right || "$rotation" == inverted ]] || die "Invalid display rotation."
  [[ "$scale" =~ ^[0-9]+([.][0-9]+)?x[0-9]+([.][0-9]+)?$ ]] || die "Invalid display scale."
  [[ "$colorspace" =~ ^[A-Za-z0-9_-]+$ ]] || die "Invalid display colorspace."

  if [[ -n "$custom_name" ]]; then
    [[ "$custom_name" =~ ^FLASH_[A-Za-z0-9._+-]{1,64}$ ]] || die "Invalid custom mode identity."
    [[ "$custom_clock" =~ ^[0-9]+([.][0-9]+)?$ ]] || die "Invalid custom modeline clock."
    awk -v v="$custom_clock" 'BEGIN { exit !(v >= 1 && v <= 2000) }' || die "Custom modeline clock is outside the supported range."
    valid_custom_timing_vector "$custom_timings" || die "Custom modeline timings are invalid, unordered or outside safe field limits."
    local -a check_timings=() check_flags=()
    IFS=',' read -r -a check_timings <<< "$custom_timings"
    [[ "${check_timings[0]}x${check_timings[4]}" == "$mode" ]] || die "Custom modeline dimensions do not match the saved resolution."
    if [[ -n "$custom_flags" ]]; then
      [[ "$custom_flags" =~ ^[A-Za-z+-]+(,[A-Za-z+-]+)*$ ]] || die "Invalid custom modeline flags."
      IFS=',' read -r -a check_flags <<< "$custom_flags"
      local flag
      for flag in "${check_flags[@]}"; do
        case "${flag,,}" in
          -hsync|+hsync|-vsync|+vsync|interlace|doublescan) ;;
          *) die "Unsupported custom modeline flag: $flag" ;;
        esac
      done
    fi
  else
    custom_clock=""; custom_timings=""; custom_flags=""
  fi

  mkdir -p "$DISPLAY_MODE_CONFIG_DIR"
  local tmp
  tmp="$(mktemp "$DISPLAY_MODE_CONFIG_DIR/.${output}.XXXXXX")"
  umask 077
  cat > "$tmp" <<EOF
OUTPUT=$output
MODE=$mode
RATE=$rate
ROTATION=$rotation
SCALE=$scale
COLORSPACE=$colorspace
CUSTOM_NAME=$custom_name
CUSTOM_CLOCK=$custom_clock
CUSTOM_TIMINGS=$custom_timings
CUSTOM_FLAGS=$custom_flags
EOF
  chmod 0600 "$tmp"
  mv -f -- "$tmp" "$DISPLAY_MODE_CONFIG_DIR/$output.conf"
  info "Saved display mode profile for $output to $DISPLAY_MODE_CONFIG_DIR/$output.conf"
}

has_active_colord_display_profile() {
  command -v colormgr >/dev/null 2>&1 || return 1
  command -v python3 >/dev/null 2>&1 || return 1
  python3 - "${TARGET_OUTPUT:-}" <<'PY' >/dev/null 2>&1
import re
import subprocess
import sys

target_output = sys.argv[1]
try:
    listing = subprocess.run(
        ["colormgr", "get-devices"],
        text=True, capture_output=True, timeout=8, check=False,
    )
except (OSError, subprocess.SubprocessError):
    raise SystemExit(1)
if listing.returncode != 0:
    raise SystemExit(1)

for block in re.split(r"\n\s*\n", listing.stdout.strip()):
    fields = {}
    metadata = {}
    for line in block.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key, value = key.strip(), value.strip()
        if key.casefold() == "metadata" and "=" in value:
            meta_key, meta_value = value.split("=", 1)
            metadata[meta_key.strip()] = meta_value.strip()
        else:
            fields[key.casefold().replace(" ", "_")] = value
    if fields.get("kind", "").casefold() != "display":
        continue
    output = metadata.get("XRANDR_name", "")
    if target_output and output != target_output:
        continue
    device_id = fields.get("device_id", "")
    if not re.fullmatch(r"[A-Za-z0-9._:/-]{1,512}", device_id):
        continue
    try:
        default_profile = subprocess.run(
            ["colormgr", "device-get-default-profile", device_id],
            text=True, capture_output=True, timeout=8, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        continue
    if default_profile.returncode == 0 and default_profile.stdout.strip():
        raise SystemExit(0)

raise SystemExit(1)
PY
}

apply_current() {
  if [[ "${XDG_SESSION_TYPE:-}" == "wayland" ]]; then
    (( QUIET )) || info "Wayland color output is compositor/colord-managed; skipping direct gamma LUT writes."
    return 0
  fi
  if has_active_colord_display_profile; then
    if (( ! QUIET )); then
      if [[ -n "$TARGET_OUTPUT" ]]; then
        info "Preserving the active colord ICC profile for $TARGET_OUTPUT; FLASH will not overwrite its calibrated gamma LUT."
      else
        info "At least one display has an active colord ICC profile; preserving calibrated display LUTs instead of applying an unmeasured global correction."
      fi
    fi
    return 0
  fi
  ensure_helper
  local -a output_args=()
  [[ -z "$TARGET_OUTPUT" ]] || output_args+=("$TARGET_OUTPUT")
  if (( QUIET )); then
    "$HELPER" apply "$BACKEND" "$BRIGHTNESS" "$CONTRAST" "$GAMMA" "$RED" "$GREEN" "$BLUE" "${output_args[@]}" >/dev/null 2>&1
  else
    "$HELPER" apply "$BACKEND" "$BRIGHTNESS" "$CONTRAST" "$GAMMA" "$RED" "$GREEN" "$BLUE" "${output_args[@]}"
  fi
}

apply_saved_output_colors() {
  [[ -d "$OUTPUT_CONFIG_DIR" ]] || return 0
  local saved_brightness="$BRIGHTNESS" saved_contrast="$CONTRAST" saved_gamma="$GAMMA"
  local saved_red="$RED" saved_green="$GREEN" saved_blue="$BLUE"
  local config key value
  for config in "$OUTPUT_CONFIG_DIR"/*.conf; do
    [[ -f "$config" ]] || continue
    TARGET_OUTPUT="${config##*/}"
    TARGET_OUTPUT="${TARGET_OUTPUT%.conf}"
    [[ "$TARGET_OUTPUT" =~ ^[A-Za-z0-9._:-]+$ ]] || { warn "Skipping an invalid per-output color profile filename."; continue; }
    BRIGHTNESS=0; CONTRAST=100; GAMMA=1.00; RED=100; GREEN=100; BLUE=100
    while IFS='=' read -r key value; do
      case "$key" in
        BRIGHTNESS) BRIGHTNESS="$value" ;;
        CONTRAST) CONTRAST="$value" ;;
        GAMMA) GAMMA="$value" ;;
        RED) RED="$value" ;;
        GREEN) GREEN="$value" ;;
        BLUE) BLUE="$value" ;;
      esac
    done < "$config"
    if ! apply_current; then
      warn "Could not restore per-display color settings for $TARGET_OUTPUT."
    fi
  done
  TARGET_OUTPUT=""
  BRIGHTNESS="$saved_brightness"; CONTRAST="$saved_contrast"; GAMMA="$saved_gamma"
  RED="$saved_red"; GREEN="$saved_green"; BLUE="$saved_blue"
}

initialize_default_color_tuning() {
  if [[ ! -f "$CONFIG_FILE" ]]; then
    load_config
    save_config
    info "Created the FLASH neutral SDR color baseline (identity gamma, neutral RGB/contrast)."
  else
    info "Preserving the existing FLASH display color settings."
  fi

  if [[ "${XDG_SESSION_TYPE:-}" == "wayland" ]]; then
    info "Wayland color output remains compositor/colord-managed; existing ICC profiles are preserved."
  elif [[ -n "${DISPLAY:-}" ]]; then
    if "$INSTALLED_SCRIPT" apply --backend auto --quiet; then
      info "Applied saved display modes and safe color settings in the active X11 session."
    else
      warn "Immediate display color application was unavailable; the login restore remains enabled."
    fi
  else
    info "Display color settings are saved for the next graphical login."
  fi
}

write_autostart() {
  mkdir -p "$AUTOSTART_DIR" "$BIN_DIR"
  cat > "$AUTOSTART_WRAPPER" <<EOF
#!/usr/bin/env sh
umask 077
STATE_DIR="\${XDG_STATE_HOME:-$HOME/.local/state}/flash-intel-color"
mkdir -p "\$STATE_DIR"
RESTORE_LOG="\$STATE_DIR/restore-last.log"
exec >>"\$RESTORE_LOG" 2>&1
printf '[FLASH][RESTORE] ===== login restore started: %s =====\\n' "\$(date -Is 2>/dev/null || date)"
if [ -n "\${DISPLAY:-}" ] && [ "\${XDG_SESSION_TYPE:-x11}" != "wayland" ]; then
  # Wait for the X server and saved display connectors; the retry is bounded so
  # unplugged external monitors cannot block login indefinitely.
  attempt=0
  while [ "\$attempt" -lt 30 ]; do
    query="\$(xrandr --query 2>/dev/null || true)"
    ready=1
    [ -n "\$query" ] || ready=0
    if [ "\$ready" -eq 1 ]; then
      for profile in "\$CONFIG_DIR"/display-modes/*.conf "\$CONFIG_DIR"/connector-properties/*.conf; do
        [ -f "\$profile" ] || continue
        output="\$(sed -n 's/^OUTPUT=//p' "\$profile" | head -n 1)"
        case "\$output" in
          ''|*[!A-Za-z0-9._:-]*) continue ;;
        esac
        printf '%s\\n' "\$query" | grep -Fq "\$output connected" || ready=0
      done
    fi
    [ "\$ready" -eq 1 ] && break
    attempt=\$((attempt + 1))
    sleep 1
  done
fi
if [ "\${XDG_SESSION_TYPE:-x11}" = "wayland" ]; then
  printf '[FLASH][RESTORE] Wayland compositor/colord owns display color output; skipping direct gamma LUT writes\\n'
else
  printf '[FLASH][RESTORE] applying display modes, connector properties and gamma profiles\\n'
  if "$INSTALLED_SCRIPT" apply --backend auto --quiet; then
    printf '[FLASH][RESTORE] display modes, connector properties and gamma restore completed\\n'
  else
    result=\$?
    printf '[FLASH][ERROR] display and gamma restore failed with exit code %s\\n' "\$result"
  fi
fi
if [ -n "\${DISPLAY:-}" ] && [ "\${XDG_SESSION_TYPE:-x11}" != "wayland" ] && [ -f "$CTM_RESTORE_FILE" ] && [ -x "$CTM_HELPER" ]; then
  printf '[FLASH][RESTORE] applying saved X11 CTM adjustments\\n'
  if python3 "$CTM_RESTORE_FILE" --state-file "$CONFIG_DIR/ctm-state.json" --helper "$CTM_HELPER"; then
    printf '[FLASH][RESTORE] CTM restore completed\\n'
  else
    printf '[FLASH][ERROR] CTM restore failed; inspect the preceding per-output status\\n'
  fi
fi
printf '[FLASH][RESTORE] ===== login restore finished: %s =====\\n' "\$(date -Is 2>/dev/null || date)"
EOF
  chmod 0755 "$AUTOSTART_WRAPPER"
  cat > "$AUTOSTART_FILE" <<EOF
[Desktop Entry]
Type=Application
Name=FLASH Intel Color Restore
Comment=Restore saved display modes, gamma and color adjustments at desktop login
Exec="$AUTOSTART_WRAPPER"
X-GNOME-Autostart-enabled=true
NoDisplay=true
EOF
  chmod 0644 "$AUTOSTART_FILE"
  info "Login restore enabled. X11 display/color/CTM settings restore after saved outputs appear; Intel frequency and panel brightness restore through the root systemd service. Wayland display modes remain compositor-managed."
}
parse_common_backend() {
  while (($#)); do
    case "$1" in
      --backend)
        (($# >= 2)) || die "--backend requires auto, x11, or kms."
        BACKEND="$2"; shift 2 ;;
      --quiet) QUIET=1; shift ;;
      *) die "Unknown option: $1" ;;
    esac
  done
  [[ "$BACKEND" == auto || "$BACKEND" == x11 || "$BACKEND" == kms ]] || die "Backend must be auto, x11, or kms."
}

autotune_command() {
  local action="${1:-show}"
  [[ $# -eq 0 ]] || shift
  local username instance profile interval=30
  username="$(id -un)"
  instance="${SYSTEMD_AUTOTUNE_UNIT_NAME}${username}.service"
  case "$action" in
    show|status)
      PYTHONPATH="$DATA_DIR" /usr/bin/python3 "$AUTOTUNE_SERVICE_FILE" show-policy --user "$username"
      if /usr/bin/systemctl is-active --quiet "$instance" 2>/dev/null; then
        info "Persistent graphics Auto-Tune service: active ($instance)"
      else
        warn "Persistent graphics Auto-Tune service is not active ($instance)"
      fi
      ;;
    set-profile)
      profile="${1:-}"
      [[ "$profile" =~ ^(auto|balanced|performance|max-performance|battery|gaming)$ ]] || die "Usage: $INSTALLED_SCRIPT autotune set-profile auto|balanced|performance|max-performance|battery|gaming"
      shift
      while (($#)); do
        case "$1" in
          --interval)
            (($# >= 2)) || die "--interval requires seconds."
            interval="$2"
            [[ "$interval" =~ ^[0-9]+$ ]] || die "Interval must be an integer."
            (( interval >= 15 && interval <= 300 )) || die "Interval must be between 15 and 300 seconds."
            shift 2 ;;
          *) die "Unknown Auto-Tune option: $1" ;;
        esac
      done
      PYTHONPATH="$DATA_DIR" /usr/bin/python3 "$AUTOTUNE_SERVICE_FILE" configure --profile "$profile" --interval "$interval"
      run_privileged_command /usr/bin/systemctl restart "$instance"
      info "Saved $profile as the persistent graphics policy. The root service has been restarted."
      ;;
    gpu-limit)
      local gpu_limit_action="${1:-}" pci watts
      [[ $# -eq 0 ]] || shift
      case "$gpu_limit_action" in
        set)
          (($# == 2)) || die "Usage: $INSTALLED_SCRIPT autotune gpu-limit set 0000:01:00.0 WATTS"
          pci="$1"; watts="$2"
          [[ "$pci" =~ ^[0-9A-Fa-f]{4}:[0-9A-Fa-f]{2}:[0-9A-Fa-f]{2}\.[0-7]$ ]] || die "Invalid PCI BDF. Expected 0000:01:00.0."
          [[ "$watts" =~ ^[0-9]+([.][0-9]{1,3})?$ ]] || die "Power limit must be a positive numeric watt value."
          PYTHONPATH="$DATA_DIR" /usr/bin/python3 "$AUTOTUNE_SERVICE_FILE" set-gpu-power-limit --pci "$pci" --watts "$watts" || die "Could not save the requested GPU power limit."
          run_privileged_command /usr/bin/systemctl restart "$instance"
          info "Saved the PCI-scoped GPU power limit; the root service will apply it when the live driver exposes a valid range."
          ;;
        clear)
          (($# == 1)) || die "Usage: $INSTALLED_SCRIPT autotune gpu-limit clear 0000:01:00.0"
          pci="$1"
          [[ "$pci" =~ ^[0-9A-Fa-f]{4}:[0-9A-Fa-f]{2}:[0-9A-Fa-f]{2}\.[0-7]$ ]] || die "Invalid PCI BDF. Expected 0000:01:00.0."
          PYTHONPATH="$DATA_DIR" /usr/bin/python3 "$AUTOTUNE_SERVICE_FILE" clear-gpu-power-limit --pci "$pci" || die "Could not clear the saved GPU power limit."
          run_privileged_command /usr/bin/systemctl restart "$instance"
          info "Removed the saved GPU power limit for $pci. The device driver now controls its power target."
          ;;
        *) die "Usage: $INSTALLED_SCRIPT autotune gpu-limit set BDF WATTS | clear BDF" ;;
      esac
      ;;
    video)
      local video_action="${1:-show}" video_profile
      [[ $# -eq 0 ]] || shift
      case "$video_action" in
        show)
          (($# == 0)) || die "Usage: $INSTALLED_SCRIPT autotune video show|set-profile NAME|reset"
          PYTHONPATH="$DATA_DIR" /usr/bin/python3 "$AUTOTUNE_SERVICE_FILE" show-video ;;
        set-profile)
          video_profile="${1:-}"
          (($# == 1)) || die "Usage: $INSTALLED_SCRIPT autotune video set-profile Standard|Cinema|Vivid|Low-light|Natural"
          PYTHONPATH="$DATA_DIR" /usr/bin/python3 "$AUTOTUNE_SERVICE_FILE" configure-video --profile "$video_profile" ;;
        reset)
          (($# == 0)) || die "Usage: $INSTALLED_SCRIPT autotune video reset"
          PYTHONPATH="$DATA_DIR" /usr/bin/python3 "$AUTOTUNE_SERVICE_FILE" reset-video ;;
        *) die "Usage: $INSTALLED_SCRIPT autotune video show|set-profile NAME|reset" ;;
      esac
      ;;
    enable) install_autotune_service ;;
    disable) remove_autotune_service ;;
    *)
      die "Usage: $INSTALLED_SCRIPT autotune show|set-profile PROFILE [--interval 15..300]|gpu-limit set BDF WATTS|gpu-limit clear BDF|video ...|enable|disable" ;;
  esac
}

main() {
  local command="${1:-help}"
  [[ $# -eq 0 ]] || shift
  case "$command" in
    install|repair)
      (( EUID != 0 )) || run_as_desktop_user "$command" "$@"
      ;;
  esac
  case "$command" in
    help|-h|--help)
      usage ;;

    install|repair)
      build_helper
      install_launcher_copy
      install_headless_components
      install_kernel_privileged_helper
      install_kms_ctm_helper
      install_autotune_service
      initialize_default_color_tuning
      write_autostart
      info "FLASH automatic color, system power and Standard video tuning is configured."
      info "Saved color settings restore at graphical login; MPV applies its profile on next launch."
      info "Root Auto-Tune service: systemctl status ${SYSTEMD_AUTOTUNE_UNIT_NAME}$(id -un).service"
      info "CLI: $INSTALLED_SCRIPT autotune show | set-profile PROFILE"
      ;;

    install-evdi)
      install_optional_evdi
      ;;

    save-connector-property)
      local connector_output="" connector_property="" connector_value=""
      while (($#)); do
        case "$1" in
          --output) (($# >= 2)) || die "--output requires a connector name."; connector_output="$2"; shift 2 ;;
          --property) (($# >= 2)) || die "--property requires a property name."; connector_property="$2"; shift 2 ;;
          --value) (($# >= 2)) || die "--value requires a property value."; connector_value="$2"; shift 2 ;;
          *) die "Unknown save-connector-property option: $1" ;;
        esac
      done
      [[ -n "$connector_output" && -n "$connector_property" && -n "$connector_value" ]] ||
        die "Usage: $0 save-connector-property --output NAME --property 'scaling mode|max bpc|Broadcast RGB|Colorspace' --value VALUE"
      save_connector_property_config "$connector_output" "$connector_property" "$connector_value"
      ;;

    save-display)
      local display_output="" display_mode="" display_rate="" display_rotation="normal" display_scale="1.0x1.0" display_colorspace="Default"
      local display_custom_name="" display_custom_clock="" display_custom_timings="" display_custom_flags=""
      while (($#)); do
        case "$1" in
          --output) (($# >= 2)) || die "--output requires a value."; display_output="$2"; shift 2 ;;
          --mode) (($# >= 2)) || die "--mode requires a value."; display_mode="$2"; shift 2 ;;
          --rate) (($# >= 2)) || die "--rate requires a value."; display_rate="$2"; shift 2 ;;
          --rotation) (($# >= 2)) || die "--rotation requires a value."; display_rotation="$2"; shift 2 ;;
          --scale) (($# >= 2)) || die "--scale requires a value."; display_scale="$2"; shift 2 ;;
          --colorspace) (($# >= 2)) || die "--colorspace requires a value."; display_colorspace="$2"; shift 2 ;;
          --custom-name) (($# >= 2)) || die "--custom-name requires a value."; display_custom_name="$2"; shift 2 ;;
          --custom-clock) (($# >= 2)) || die "--custom-clock requires a value."; display_custom_clock="$2"; shift 2 ;;
          --custom-timings) (($# >= 2)) || die "--custom-timings requires a value."; display_custom_timings="$2"; shift 2 ;;
          --custom-flags) (($# >= 2)) || die "--custom-flags requires a value."; display_custom_flags="$2"; shift 2 ;;
          *) die "Unknown save-display option: $1" ;;
        esac
      done
      [[ -n "$display_output" && -n "$display_mode" ]] || die "Usage: $0 save-display --output NAME --mode WIDTHxHEIGHT [--rate HZ] [--rotation normal|left|right|inverted] [--scale XxY] [--colorspace VALUE] [--custom-name NAME --custom-clock MHZ --custom-timings H,H,H,H,V,V,V,V --custom-flags FLAGS]"
      save_display_config "$display_output" "$display_mode" "$display_rate" "$display_rotation" "$display_scale" "$display_colorspace" "$display_custom_name" "$display_custom_clock" "$display_custom_timings" "$display_custom_flags"
      ;;

    reset-display)
      local reset_output=""
      if (($#)); then
        [[ "$1" == "--output" && $# -ge 2 ]] || die "Usage: $0 reset-display [--output NAME]"
        reset_output="$2"
        shift 2
        (($# == 0)) || die "Unexpected reset-display arguments."
        [[ "$reset_output" =~ ^[A-Za-z0-9._:-]{1,64}$ ]] || die "Invalid display output name."
        rm -f -- "$DISPLAY_MODE_CONFIG_DIR/$reset_output.conf"
        rm -f -- "$CONNECTOR_PROPERTY_CONFIG_DIR/$reset_output-"*.conf
        local legacy_output
        legacy_output="$(sed -n 's/^OUTPUT=//p' "$DISPLAY_CONFIG" 2>/dev/null | head -n 1)"
        [[ "$legacy_output" != "$reset_output" ]] || rm -f -- "$DISPLAY_CONFIG"
        remove_saved_layout_output "$reset_output" || warn "The saved multi-display layout entry could not be removed."
        info "Saved display-mode restoration removed for $reset_output."
      else
        rm -f -- "$DISPLAY_MODE_CONFIG_DIR"/*.conf "$DISPLAY_CONFIG"
        rm -f -- "$CONNECTOR_PROPERTY_CONFIG_DIR"/*.conf
        rm -f -- "$CONFIG_DIR/display-layout.json"
        info "All saved display-mode and multi-display layout profiles removed."
      fi
      ;;

    status)
      parse_common_backend "$@"
      ensure_helper
      "$HELPER" status "$BACKEND" ;;

    autotune)
      autotune_command "$@" ;;

    apply)
      parse_common_backend "$@"
      load_config
      # Restore physical output modes and connector signalling before gamma LUTs:
      # xrandr mode changes can reset the CRTC gamma state.
      apply_saved_display
      apply_current
      apply_saved_output_colors
      (( QUIET )) || info "Saved display modes, connector properties, global color and per-display gamma profiles applied."
      ;;

    preview)
      load_config
      while (($#)); do
        case "$1" in
          --brightness) (($# >= 2)) || die "--brightness requires a value."; BRIGHTNESS="$2"; shift 2 ;;
          --contrast) (($# >= 2)) || die "--contrast requires a value."; CONTRAST="$2"; shift 2 ;;
          --gamma) (($# >= 2)) || die "--gamma requires a value."; GAMMA="$2"; shift 2 ;;
          --red) (($# >= 2)) || die "--red requires a value."; RED="$2"; shift 2 ;;
          --green) (($# >= 2)) || die "--green requires a value."; GREEN="$2"; shift 2 ;;
          --blue) (($# >= 2)) || die "--blue requires a value."; BLUE="$2"; shift 2 ;;
          --backend) (($# >= 2)) || die "--backend requires a value."; BACKEND="$2"; shift 2 ;;
          --output) (($# >= 2)) || die "--output requires a value."; TARGET_OUTPUT="$2"; shift 2 ;;
          *) die "Unknown preview option: $1" ;;
        esac
      done
      [[ "$BACKEND" == auto || "$BACKEND" == x11 ]] || die "Per-output color previews require the X11 backend."
      [[ "$TARGET_OUTPUT" =~ ^[A-Za-z0-9._:-]{1,64}$ ]] || die "preview requires a valid --output NAME."
      apply_current
      info "Temporary per-output color preview applied; no settings file was changed."
      ;;

    set)
      load_config
      while (($#)); do
        case "$1" in
          --brightness) (($# >= 2)) || die "--brightness requires a value."; BRIGHTNESS="$2"; shift 2 ;;
          --contrast) (($# >= 2)) || die "--contrast requires a value."; CONTRAST="$2"; shift 2 ;;
          --gamma) (($# >= 2)) || die "--gamma requires a value."; GAMMA="$2"; shift 2 ;;
          --red) (($# >= 2)) || die "--red requires a value."; RED="$2"; shift 2 ;;
          --green) (($# >= 2)) || die "--green requires a value."; GREEN="$2"; shift 2 ;;
          --blue) (($# >= 2)) || die "--blue requires a value."; BLUE="$2"; shift 2 ;;
          --backend) (($# >= 2)) || die "--backend requires a value."; BACKEND="$2"; shift 2 ;;
          --output) (($# >= 2)) || die "--output requires a value."; TARGET_OUTPUT="$2"; shift 2 ;;
          *) die "Unknown set option: $1" ;;
        esac
      done
      [[ "$BACKEND" == auto || "$BACKEND" == x11 || "$BACKEND" == kms ]] || die "Backend must be auto, x11, or kms."
      if [[ -n "$TARGET_OUTPUT" ]]; then
        [[ "$TARGET_OUTPUT" =~ ^[A-Za-z0-9._:-]+$ ]] || die "Invalid XRandR output name."
        [[ "$BACKEND" == auto || "$BACKEND" == x11 ]] || die "Per-output profiles require the X11 backend."
        apply_current
        save_output_config
        info "Per-display color settings applied and saved for $TARGET_OUTPUT."
      else
        apply_current
        save_config
        info "Global color settings applied and saved to $CONFIG_FILE"
      fi
      ;;

    reset)
      parse_common_backend "$@"
      BRIGHTNESS=0; CONTRAST=100; GAMMA=1.00; RED=100; GREEN=100; BLUE=100
      apply_current
      save_config
      info "Neutral gamma settings applied and saved."
      ;;

    autostart)
      local action="${1:-}"
      case "$action" in
        enable)
          [[ -x "$INSTALLED_SCRIPT" ]] || die "Run '$0 install' first so the CLI is installed in $BIN_DIR."
          install_kernel_privileged_helper
          install_autotune_service
          write_autostart ;;
        disable)
          rm -f "$AUTOSTART_FILE" "$AUTOSTART_WRAPPER"
          remove_autotune_service
          info "FLASH boot Auto-Tune and login color restore disabled; saved profiles were kept." ;;
        *) die "Usage: $0 autostart enable|disable" ;;
      esac
      ;;

    uninstall)
      remove_legacy_gui_artifacts
      remove_autotune_service
      remove_kernel_restore_service
      remove_kms_ctm_helper
      remove_kernel_privileged_helper
      rm -f -- "$AUTOSTART_FILE" "$AUTOSTART_WRAPPER" "$HELPER" "$INSTALLED_SCRIPT" "$KERNEL_BACKEND_FILE" "$AUTOTUNE_BACKEND_FILE" "$AUTOTUNE_SERVICE_FILE" "$GPU_CONTROL_BACKEND_FILE" "$GPU_COLOR_BACKEND_FILE" "$COLOR_PIPELINE_FILE" "$KMS_CTM_HELPER" "$CTM_HELPER" "$DDC_MODULE_FILE" "$DISPLAY_BACKEND_FILE" "$MEMORY_BACKEND_FILE" "$GAMING_BACKEND_FILE" "$FAN_BACKEND_FILE" "$CTM_RESTORE_FILE"
      info "Removed FLASH headless services, CLI helpers and user-session color restore. Saved profiles remain under $CONFIG_DIR."
      ;;

    *)
      usage
      die "Unknown command: $command" ;;
  esac
}

main "$@"