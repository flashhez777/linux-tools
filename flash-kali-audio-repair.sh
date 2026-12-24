#!/usr/bin/env bash
# FLASH // Kali Linux Dummy Output Audio Repair
# FLASH_KALI_AUDIO_REPAIR_V1

set -Eeuo pipefail

readonly SCRIPT_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-audio-repair.sh"
readonly SCRIPT_MARKER="FLASH_KALI_AUDIO_REPAIR_V1"
readonly APT_DPKG_LOCK_TIMEOUT_SECONDS=600
readonly APT_METADATA_LOCK_TIMEOUT_SECONDS=600
readonly APT_LOCK_RETRY_INTERVAL_SECONDS=5
readonly CONTROL_CENTER_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash_audio_control_center.py"
readonly CONTROL_CENTER_MARKER="FLASH_AUDIO_CONTROL_CENTER_V1"
readonly LATENCY_TUNER_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-audio-latency-tuner.py"
readonly LATENCY_TUNER_MARKER="FLASH_AUDIO_LATENCY_TUNER_V1"
readonly AVS_FIX_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-intel-avs-audio-fix.sh"
readonly AVS_FIX_MARKER="FLASH_KALI_INTEL_AVS_AUDIO_FIX_V1"

log()  { printf '[FLASH][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }

usage() {
    cat <<'USAGE'
FLASH // Kali Linux Dummy Output Audio Repair

Detects and repairs common Kali/Debian desktop audio-stack failures that
produce "Dummy Output" or no playback devices. It preserves the currently
active sound server (PipeWire or native PulseAudio), installs missing Linux
packages/firmware, restarts only the current user's audio services, and
checks whether real output sinks reappear.

Run from a terminal inside the logged-in graphical desktop session, as your
normal user (never with sudo):

  tmp="$(mktemp)" && curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-audio-repair.sh -o "$tmp" && bash "$tmp"; flash_exit_code=$?; rm -f -- "$tmp"; exit "$flash_exit_code"

Diagnostic report only; no packages or services are changed:

  tmp="$(mktemp)" && curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-audio-repair.sh -o "$tmp" && bash "$tmp" --diagnose; flash_exit_code=$?; rm -f -- "$tmp"; exit "$flash_exit_code"

Options:
  --diagnose   Print hardware, ALSA, sound-server and output-sink diagnostics.
  --repair     Install missing audio packages and restart the detected user
               audio stack. This is the default action.
  --help       Show this help.

Safety:
  - Does not remove PulseAudio or PipeWire packages or switch sound servers.
  - Does not run a full system upgrade or automatically reboot.
  - Does not overwrite audio configuration or reset ALSA mixer levels.
  - Does not unload drivers or delete package lock files.
  - If Intel hardware has no ALSA card and the kernel log shows the AVS probe
    call trace, the installer applies the bundled reversible legacy-HDA fallback.
  - The control panel includes Soft, Dynamic, Night, Voice, Bass and Cinema
    profiles, adjustable intensity, optional per-user login application,
    HRTF virtual surround, PipeWire latency profiles and Dolby endpoint reporting.
  - On PipeWire systems, the installer adds pipewire-bin tools and EasyEffects
    when available, creates/applies FLASH Dynamic at 65%, and saves it for login.
  - It installs a reversible XRUN-aware latency tuner (raises quantum on new
    errors, lowers only after six stable samples) and a throttled audio recovery
    service. Both run in the current user's systemd session.
  - Firmware installation refreshes module indexes for installed kernels and
    rebuilds existing initramfs images when Intel audio firmware changes.
  - Root actions are limited to package/firmware management, module probing,
    initramfs maintenance and the evidence-gated reversible Intel AVS fallback.
  - Audio processing stays in the logged-in user session; PipeWire is never
    run as root and no arbitrary kernel writes are performed.
  - A software repair cannot create hardware missing from the kernel or VM.
USAGE
}

[[ "${1:-}" == "--help" || "${1:-}" == "-h" ]] && { usage; exit 0; }
MODE="${1:---repair}"
[[ "$#" -le 1 ]] || fail "Unexpected arguments: $*"
case "$MODE" in
    --diagnose|--repair) ;;
    *) fail "Unsupported option: $MODE" ;;
esac

[[ "$EUID" -ne 0 ]] || fail "Run this script as your normal desktop user, not with sudo. It must control your user audio session."
[[ -r /etc/os-release ]] || fail "Cannot read /etc/os-release; unable to identify this Linux distribution."
# shellcheck disable=SC1091
. /etc/os-release
case "${ID:-}" in
    kali|debian|ubuntu) ;;
    *)
        case " ${ID_LIKE:-} " in
            *" debian "*) ;;
            *) fail "This script supports Kali and Debian-family distributions. Detected: ${PRETTY_NAME:-unknown}." ;;
        esac
        ;;
esac

# systemctl --user requires the logged-in desktop user's runtime bus.
if [[ -z "${XDG_RUNTIME_DIR:-}" && -d "/run/user/$(id -u)" ]]; then
    export XDG_RUNTIME_DIR="/run/user/$(id -u)"
fi

AUDIO_CONTROLLERS=""
AUDIO_INTEL=0
AUDIO_STACK=""
NEW_INTEL_FIRMWARE=0

collect_audio_hardware() {
    if command -v lspci >/dev/null 2>&1; then
        AUDIO_CONTROLLERS="$(lspci -nnk 2>/dev/null | grep -A3 -Ei 'audio device|multimedia audio controller|audio controller' || true)"
    else
        local device device_class vendor_id device_id
        for device in /sys/bus/pci/devices/*; do
            [[ -r "$device/class" && -r "$device/vendor" && -r "$device/device" ]] || continue
            device_class="$(<"$device/class")"
            [[ "$device_class" == 0x0401* || "$device_class" == 0x0403* ]] || continue
            vendor_id="$(<"$device/vendor")"
            device_id="$(<"$device/device")"
            AUDIO_CONTROLLERS+="${device##*/} Audio controller [${vendor_id#0x}:${device_id#0x}]\n"
        done
    fi
    if grep -Eqi '8086|Intel Corporation' <<<"$AUDIO_CONTROLLERS"; then
        AUDIO_INTEL=1
    fi
}

unit_is_available() {
    systemctl --user cat "$1" >/dev/null 2>&1
}

unit_is_active() {
    systemctl --user is-active --quiet "$1" 2>/dev/null
}

package_is_installed() {
    dpkg-query -W -f='${db:Status-Status}' "$1" 2>/dev/null | grep -qx installed
}

detect_audio_stack() {
    local server_name="" desktop_hint=""
    if command -v pactl >/dev/null 2>&1; then
        server_name="$(pactl info 2>/dev/null | sed -n 's/^Server Name: //p' | head -n1 || true)"
    fi
    if grep -qi 'pipewire' <<<"$server_name"; then
        AUDIO_STACK="pipewire"
        return
    elif [[ -n "$server_name" ]]; then
        # A working native PulseAudio server is intentionally preserved.
        AUDIO_STACK="pulseaudio"
        return
    fi

    if unit_is_active pipewire-pulse.service; then
        AUDIO_STACK="pipewire"
        return
    elif unit_is_active pulseaudio.service; then
        AUDIO_STACK="pulseaudio"
        return
    fi

    # Some desktop sessions launch PulseAudio directly instead of through a
    # systemd user unit. Preserve that live daemon if pactl cannot reach it.
    if ps -u "$(id -u)" -o comm= 2>/dev/null | grep -qx 'pulseaudio'; then
        AUDIO_STACK="pulseaudio"
        return
    elif unit_is_active pipewire.service; then
        AUDIO_STACK="pipewire"
        return
    fi

    desktop_hint="${XDG_CURRENT_DESKTOP:-} ${DESKTOP_SESSION:-}"
    if grep -Eqi 'KDE|Plasma' <<<"$desktop_hint"; then
        AUDIO_STACK="pulseaudio"
    elif package_is_installed pulseaudio && ! package_is_installed pipewire-audio; then
        AUDIO_STACK="pulseaudio"
    else
        # Current standard Kali XFCE/GNOME installations use PipeWire.
        AUDIO_STACK="pipewire"
    fi
}

should_apply_intel_avs_fallback() {
    # Never apply the Intel-specific boot workaround to other vendors or to a
    # machine where ALSA has already registered a working hardware card.
    [[ "$AUDIO_INTEL" -eq 1 ]] || return 1
    command -v aplay >/dev/null 2>&1 || return 1
    if aplay -l 2>&1 | grep -qE '^card [0-9]+'; then
        return 1
    fi
    # If the fallback is already active, do not repeatedly rewrite boot files.
    if [[ -r /proc/cmdline ]] && grep -qw 'module_blacklist=snd_soc_avs' /proc/cmdline &&
       grep -qw 'snd_intel_dspcfg.dsp_driver=1' /proc/cmdline; then
        return 1
    fi

    local kernel_log
    if command -v dmesg >/dev/null 2>&1; then
        kernel_log="$(sudo dmesg --color=never 2>/dev/null || dmesg --color=never 2>/dev/null || true)"
    else
        return 1
    fi

    # Require the AVS probe symbols plus a kernel call trace/warning. An Intel
    # PCI ID alone is not evidence that AVS is broken.
    grep -Fq 'avs_pci_probe' <<<"$kernel_log" &&
        grep -Fq 'snd_intel_dsp_driver_probe' <<<"$kernel_log" &&
        grep -Eq 'Call Trace:|WARNING:|BUG:|Oops:' <<<"$kernel_log"
}

print_diagnostics() {
    printf '\n============================================================\n'
    printf ' FLASH // KALI AUDIO DIAGNOSTICS\n'
    printf '============================================================\n'
    printf 'OS: %s\n' "${PRETTY_NAME:-unknown}"
    printf 'Kernel: %s\n' "$(uname -r 2>/dev/null || printf 'unknown')"
    printf 'Desktop: %s\n' "${XDG_CURRENT_DESKTOP:-${DESKTOP_SESSION:-unknown}}"
    printf 'User session: %s (UID %s)\n' "${USER:-unknown}" "$(id -u)"

    printf '\nDetected PCI audio controller(s):\n'
    if [[ -n "$AUDIO_CONTROLLERS" ]]; then
        printf '%s\n' "$AUDIO_CONTROLLERS"
    else
        printf 'No PCI audio controller detected. USB, virtual, Bluetooth or platform audio may still be present.\n'
    fi

    printf '\nALSA playback devices:\n'
    if command -v aplay >/dev/null 2>&1; then
        aplay -l 2>&1 || true
    else
        printf 'aplay is unavailable (alsa-utils is not installed).\n'
    fi

    printf '\nSound server:\n'
    if command -v pactl >/dev/null 2>&1; then
        pactl info 2>&1 | grep -E '^(Server Name|Server String|Default Sink|Default Source):' || true
    else
        printf 'pactl is unavailable (pulseaudio-utils may be missing).\n'
    fi

    printf '\nOutput sinks:\n'
    if command -v pactl >/dev/null 2>&1; then
        local sinks
        sinks="$(pactl list short sinks 2>/dev/null || true)"
        if [[ -n "$sinks" ]]; then printf '%s\n' "$sinks"; else printf 'No PulseAudio-compatible output sinks are visible.\n'; fi
    else
        printf 'pactl is unavailable.\n'
    fi

    printf '\nPipeWire graph:\n'
    if command -v wpctl >/dev/null 2>&1; then
        wpctl status 2>&1 | head -n 55 || true
    else
        printf 'wpctl is unavailable.\n'
    fi

    printf '\nALSA kernel card registry:\n'
    if [[ -r /proc/asound/cards ]]; then
        cat /proc/asound/cards
    else
        printf '/proc/asound/cards is not available.\n'
    fi

    printf '\nAudio driver bindings:\n'
    for device in /sys/bus/pci/devices/*; do
        [[ -r "$device/class" ]] || continue
        device_class="$(<"$device/class")"
        [[ "$device_class" == 0x0401* || "$device_class" == 0x0403* ]] || continue
        printf '%s: ' "${device##*/}"
        if [[ -L "$device/driver" ]]; then
            readlink -f "$device/driver" | sed 's#^.*/##'
        else
            printf 'NO DRIVER BOUND\n'
        fi
    done

    printf '\nKernel boot and module configuration:\n'
    printf 'Kernel command line: %s\n' "$(cat /proc/cmdline 2>/dev/null || printf 'unavailable')"
    if command -v modprobe >/dev/null 2>&1; then
        modprobe -c 2>/dev/null | grep -Ei '(^options snd|^blacklist snd|^install snd)' | head -n 40 || true
    fi
    printf '\nAudio firmware repository configuration:\n'
    if grep -RhsE '^[[:space:]]*(Components:.*non-free-firmware|deb .*non-free-firmware)' \
        /etc/apt/sources.list /etc/apt/sources.list.d 2>/dev/null | head -n 10; then
        :
    else
        printf 'No active non-free-firmware component found in the standard APT source files.\n'
    fi

    printf '\nDolby / HDMI output formats reported by the audio server:\n'
    if command -v pactl >/dev/null 2>&1; then
        pactl list sinks 2>/dev/null | grep -Ei -C2 "formats:|ac-?3|e-?ac-?3|truehd|dolby atmos" | head -100 || true
    else
        printf 'pactl is unavailable.\\n'
    fi
    printf '\nFLASH Audio Control Center and enhancement packages:\n'
    dpkg-query -W easyeffects lsp-plugins-lv2 libmysofa1 pipewire-bin python3-tk pavucontrol 2>/dev/null || true
    [[ -x /usr/local/bin/flash-audio-control-center ]] && printf 'Control panel: /usr/local/bin/flash-audio-control-center\\n' || true

    printf '\nLoaded sound modules:\n'
    if command -v lsmod >/dev/null 2>&1; then
        lsmod 2>/dev/null | grep -E '^(snd|soundwire)' || true
    fi
    printf '\n'
}

collect_audio_hardware
detect_audio_stack

if [[ "$MODE" == "--diagnose" ]]; then
    print_diagnostics
    exit 0
fi

command -v apt-get >/dev/null 2>&1 || fail "apt-get is missing. This script requires APT-based Kali/Debian."
command -v apt-cache >/dev/null 2>&1 || fail "apt-cache is missing."
command -v sudo >/dev/null 2>&1 || fail "sudo is required to install packages. Run from an administrator-capable desktop account."

log "Detected audio stack: $AUDIO_STACK"
if [[ "$AUDIO_STACK" == "pipewire" ]]; then
    log "Using the PipeWire audio stack; pipewire-pulse will be retained."
    PACKAGES=(pipewire-audio alsa-utils alsa-ucm-conf pciutils pavucontrol)
else
    log "Detected native PulseAudio; preserving it rather than switching to PipeWire."
    PACKAGES=(pulseaudio pulseaudio-utils alsa-utils alsa-ucm-conf pciutils pavucontrol)
fi

# This addition does not switch, migrate or remove the detected sound-server stack.
OPTIONAL_AUDIO_PACKAGES=(python3-tk)
if [[ "$AUDIO_STACK" == "pipewire" ]]; then
    OPTIONAL_AUDIO_PACKAGES+=(pulseaudio-utils easyeffects lsp-plugins-lv2 libmysofa1 pipewire-bin)
else
    warn "Native PulseAudio detected: EasyEffects and PipeWire HRTF are unavailable; Dolby endpoint reporting and device controls remain available."
fi

run_apt_update() {
    local update_log started elapsed
    update_log="$(mktemp "${TMPDIR:-/tmp}/flash-audio-apt-update.XXXXXX")"
    started=$SECONDS
    while true; do
        if sudo apt-get \
            -o "DPkg::Lock::Timeout=$APT_DPKG_LOCK_TIMEOUT_SECONDS" \
            -o 'Acquire::Retries=3' update 2>&1 | tee "$update_log"; then
            rm -f -- "$update_log"
            return 0
        fi
        if grep -Eqi 'Could not get lock|Unable to acquire .*lock|lists/lock' "$update_log"; then
            elapsed=$((SECONDS - started))
            if (( elapsed >= APT_METADATA_LOCK_TIMEOUT_SECONDS )); then
                rm -f -- "$update_log"
                return 1
            fi
            warn "APT lists lock is busy; retrying in ${APT_LOCK_RETRY_INTERVAL_SECONDS}s (${elapsed}/${APT_METADATA_LOCK_TIMEOUT_SECONDS}s elapsed)."
            sleep "$APT_LOCK_RETRY_INTERVAL_SECONDS"
            continue
        fi
        rm -f -- "$update_log"
        return 1
    done
}

log "Refreshing APT metadata. No system upgrade will be run."
if ! run_apt_update; then
    fail "APT metadata refresh failed or the APT lists lock wait expired. Check network/repository configuration and rerun. Never delete dpkg or APT lock files."
fi

package_available() {
    local candidate
    candidate="$(apt-cache policy "$1" 2>/dev/null | awk '/Candidate:/ {print $2; exit}')"
    [[ -n "$candidate" && "$candidate" != "(none)" ]]
}

if [[ "$AUDIO_INTEL" -eq 1 ]]; then
    log "Intel PCI audio hardware detected; checking Intel audio firmware."
    for firmware_package in firmware-sof-signed firmware-intel-sound; do
        if package_available "$firmware_package"; then
            PACKAGES+=("$firmware_package")
            if ! package_is_installed "$firmware_package"; then
                NEW_INTEL_FIRMWARE=1
            fi
        else
            warn "$firmware_package has no APT candidate in the current repositories; skipping it."
            warn "Check that Kali's non-free-firmware component is enabled: https://www.kali.org/docs/general-use/kali-apt-sources/"
        fi
    done
fi

AVAILABLE_PACKAGES=()
for package in "${PACKAGES[@]}"; do
    if package_available "$package"; then
        AVAILABLE_PACKAGES+=("$package")
    else
        case "$package" in
            pavucontrol|firmware-sof-signed|firmware-intel-sound|python3-tk|pulseaudio-utils|easyeffects|lsp-plugins-lv2|libmysofa1)
                warn "Optional package '$package' is unavailable; skipping it."
                ;;
            *)
                fail "Required package '$package' has no APT candidate. Check the Kali repository configuration."
                ;;
        esac
    fi
done

for package in "${OPTIONAL_AUDIO_PACKAGES[@]}"; do
    if package_available "$package"; then
        AVAILABLE_PACKAGES+=("$package")
    else
        warn "Optional audio component $package has no APT candidate; skipping it."
    fi
done

log "Installing audio packages: ${AVAILABLE_PACKAGES[*]}"
log "APT will wait up to $APT_DPKG_LOCK_TIMEOUT_SECONDS seconds for the dpkg lock if another package manager is running."
if ! sudo env DEBIAN_FRONTEND=noninteractive apt-get \
    -o "DPkg::Lock::Timeout=$APT_DPKG_LOCK_TIMEOUT_SECONDS" \
    install -y --no-install-recommends "${AVAILABLE_PACKAGES[@]}"; then
    fail "APT could not install the requested audio packages. Let the active package manager finish, then rerun. Never delete dpkg or APT lock files."
fi

printf '\n'
# Install the shared user-session audio control panel; keep the Python CLI usable
# even when Tkinter is unavailable. The launcher is staged as real multiline text.
CONTROL_CENTER_INSTALLED=0
CONTROL_CENTER_TMP=""
CONTROL_CENTER_CACHE=""
LATENCY_TUNER_TMP=""
LATENCY_TUNER_LAUNCHER_TMP=""
CONTROL_CENTER_LAUNCHER_TMP=""
CONTROL_CENTER_DESKTOP_TMP=""
if command -v curl >/dev/null 2>&1 && command -v python3 >/dev/null 2>&1; then
    CONTROL_CENTER_TMP="$(mktemp "${TMPDIR:-/tmp}/flash-audio-control-center.XXXXXX.py")"
    CONTROL_CENTER_CACHE="${CONTROL_CENTER_TMP}.pycache"
    LATENCY_TUNER_TMP="$(mktemp "${TMPDIR:-/tmp}/flash-audio-latency-tuner.XXXXXX.py")"
    LATENCY_TUNER_LAUNCHER_TMP="$(mktemp "${TMPDIR:-/tmp}/flash-audio-latency-launcher.XXXXXX")"
    CONTROL_CENTER_LAUNCHER_TMP="$(mktemp "${TMPDIR:-/tmp}/flash-audio-launcher.XXXXXX")"
    CONTROL_CENTER_DESKTOP_TMP="$(mktemp "${TMPDIR:-/tmp}/flash-audio-desktop.XXXXXX")"
    if curl --fail --location --silent --show-error --retry 3 --connect-timeout 15 --max-time 180 --proto '=https' --tlsv1.2 "$CONTROL_CENTER_URL" --output "$CONTROL_CENTER_TMP" &&
       grep -Fq "$CONTROL_CENTER_MARKER" "$CONTROL_CENTER_TMP" &&
       curl --fail --location --silent --show-error --retry 3 --connect-timeout 15 --max-time 180 --proto '=https' --tlsv1.2 "$LATENCY_TUNER_URL" --output "$LATENCY_TUNER_TMP" &&
       grep -Fq "$LATENCY_TUNER_MARKER" "$LATENCY_TUNER_TMP" &&
       PYTHONPYCACHEPREFIX="$CONTROL_CENTER_CACHE" python3 -m py_compile "$CONTROL_CENTER_TMP" "$LATENCY_TUNER_TMP"; then
        cat > "$CONTROL_CENTER_LAUNCHER_TMP" <<'FLASH_LAUNCHER'
#!/bin/sh
exec /usr/bin/python3 /usr/local/lib/flash-audio-control-center/flash_audio_control_center.py "$@"
FLASH_LAUNCHER
        cat > "$CONTROL_CENTER_DESKTOP_TMP" <<'FLASH_DESKTOP'
[Desktop Entry]
Type=Application
Name=FLASH Audio Control Center
Comment=Audio devices, tuned EasyEffects profiles, latency and recovery controls
Exec=/usr/local/bin/flash-audio-control-center
Icon=audio-card
Terminal=false
Categories=Settings;AudioVideo;
FLASH_DESKTOP
        cat > "$LATENCY_TUNER_LAUNCHER_TMP" <<'FLASH_LATENCY_LAUNCHER'
#!/bin/sh
exec /usr/bin/python3 /usr/local/lib/flash-audio-latency-tuner/flash-audio-latency-tuner.py "$@"
FLASH_LATENCY_LAUNCHER
        chmod 0755 "$CONTROL_CENTER_LAUNCHER_TMP" "$LATENCY_TUNER_LAUNCHER_TMP"
        chmod 0644 "$CONTROL_CENTER_DESKTOP_TMP"
        if /bin/sh -n "$CONTROL_CENTER_LAUNCHER_TMP" &&
           /bin/sh -n "$LATENCY_TUNER_LAUNCHER_TMP" &&
           grep -Fq 'exec /usr/bin/python3 /usr/local/lib/flash-audio-control-center/flash_audio_control_center.py "$@"' "$CONTROL_CENTER_LAUNCHER_TMP" &&
           grep -Fq 'exec /usr/bin/python3 /usr/local/lib/flash-audio-latency-tuner/flash-audio-latency-tuner.py "$@"' "$LATENCY_TUNER_LAUNCHER_TMP" &&
           sudo install -d -m 0755 /usr/local/lib/flash-audio-control-center /usr/local/lib/flash-audio-latency-tuner /usr/share/applications &&
           sudo install -m 0644 "$CONTROL_CENTER_TMP" /usr/local/lib/flash-audio-control-center/flash_audio_control_center.py &&
           sudo install -m 0644 "$LATENCY_TUNER_TMP" /usr/local/lib/flash-audio-latency-tuner/flash-audio-latency-tuner.py &&
           sudo install -m 0755 "$CONTROL_CENTER_LAUNCHER_TMP" /usr/local/bin/flash-audio-control-center &&
           sudo install -m 0755 "$LATENCY_TUNER_LAUNCHER_TMP" /usr/local/bin/flash-audio-latency-tuner &&
           sudo install -m 0644 "$CONTROL_CENTER_DESKTOP_TMP" /usr/share/applications/flash-audio-control-center.desktop &&
           sudo /bin/sh -n /usr/local/bin/flash-audio-control-center &&
           sudo /bin/sh -n /usr/local/bin/flash-audio-latency-tuner &&
           sudo test -x /usr/local/bin/flash-audio-control-center &&
           sudo test -x /usr/local/bin/flash-audio-latency-tuner; then
            CONTROL_CENTER_INSTALLED=1
            log "Installed and validated FLASH Audio Control Center launcher."
            if ! python3 -c 'import tkinter' >/dev/null 2>&1; then
                warn "Tkinter is unavailable; the CLI, automatic profiles and recovery service are installed, but the graphical panel requires python3-tk."
            fi
        else
            warn "Control-center installation or launcher validation failed; continuing with core audio repair."
        fi
    else
        warn "Control-center download, marker validation or Python compilation failed; continuing with core audio repair."
    fi
else
    warn "curl or Python 3 is missing; continuing with core audio repair without the control center."
fi
[[ -z "$CONTROL_CENTER_TMP" ]] || rm -f -- "$CONTROL_CENTER_TMP"
[[ -z "$CONTROL_CENTER_CACHE" ]] || rm -rf -- "$CONTROL_CENTER_CACHE"
[[ -z "$LATENCY_TUNER_TMP" ]] || rm -f -- "$LATENCY_TUNER_TMP"
[[ -z "$LATENCY_TUNER_LAUNCHER_TMP" ]] || rm -f -- "$LATENCY_TUNER_LAUNCHER_TMP"
[[ -z "$CONTROL_CENTER_LAUNCHER_TMP" ]] || rm -f -- "$CONTROL_CENTER_LAUNCHER_TMP"
[[ -z "$CONTROL_CENTER_DESKTOP_TMP" ]] || rm -f -- "$CONTROL_CENTER_DESKTOP_TMP"
printf '\n'
log "Rebuilding audio module indexes for every installed kernel and refreshing initramfs after new Intel firmware..."
if command -v depmod >/dev/null 2>&1; then
    shopt -s nullglob
    MODULE_KERNEL_DIRS=(/lib/modules/*)
    shopt -u nullglob
    if (("${#MODULE_KERNEL_DIRS[@]}" == 0)); then
        warn "No installed kernel module directories were found under /lib/modules."
    fi
    for module_dir in "${MODULE_KERNEL_DIRS[@]}"; do
        kernel_version="${module_dir##*/}"
        if sudo depmod -a "$kernel_version"; then
            log "Rebuilt module dependency indexes for kernel $kernel_version."
        else
            warn "depmod failed for installed kernel $kernel_version."
        fi
    done
fi
if [[ "$NEW_INTEL_FIRMWARE" -eq 1 ]]; then
    if command -v update-initramfs >/dev/null 2>&1; then
        if sudo update-initramfs -u -k all; then
            log "Updated existing initramfs images so installed Intel audio firmware is available on future boots."
        else
            warn "update-initramfs failed. Firmware is installed, but early-boot images may need manual repair."
        fi
    else
        warn "update-initramfs is unavailable; the installed firmware will still be loaded from the root filesystem when requested."
    fi
fi
if command -v modprobe >/dev/null 2>&1; then
    PROBED_AUDIO_DEVICES=0
    for device in /sys/bus/pci/devices/*; do
        [[ -r "$device/class" && -r "$device/modalias" ]] || continue
        device_class="$(<"$device/class")"
        [[ "$device_class" == 0x0401* || "$device_class" == 0x0403* ]] || continue
        modalias="$(<"$device/modalias")"
        [[ -n "$modalias" ]] || continue
        PROBED_AUDIO_DEVICES=$((PROBED_AUDIO_DEVICES + 1))
        if sudo modprobe -b "$modalias"; then
            log "Requested the kernel-matched driver for PCI audio device ${device##*/}."
        else
            warn "No loadable kernel module matched PCI audio device ${device##*/} (or its probe failed)."
        fi
    done

    # USB Audio interfaces are independent of PCI audio controllers.
    for interface in /sys/bus/usb/devices/*:*; do
        [[ -r "$interface/bInterfaceClass" && -r "$interface/modalias" ]] || continue
        [[ "$(<"$interface/bInterfaceClass")" == "01" ]] || continue
        modalias="$(<"$interface/modalias")"
        [[ -n "$modalias" ]] || continue
        PROBED_AUDIO_DEVICES=$((PROBED_AUDIO_DEVICES + 1))
        if sudo modprobe -b "$modalias"; then
            log "Requested the kernel-matched driver for USB audio interface ${interface##*/}."
        else
            warn "Could not load a kernel module for USB audio interface ${interface##*/}."
        fi
    done
    if (( PROBED_AUDIO_DEVICES == 0 )); then
        warn "No PCI audio controller or USB Audio interface was found in sysfs."
    fi
else
    warn "modprobe is unavailable; audio hardware drivers could not be re-probed."
fi
if command -v udevadm >/dev/null 2>&1; then
    sudo udevadm settle --timeout=15 || warn "udevadm did not settle within 15 seconds."
fi

printf '\n'
log "Restarting only the detected audio stack in the current user's systemd session..."
if ! systemctl --user show-environment >/dev/null 2>&1; then
    warn "The current user's systemd session bus is unavailable. Packages were installed, but audio services could not be restarted. Log into the graphical desktop and rerun --repair."
else
    systemctl --user daemon-reload || warn "Could not reload the user systemd manager."
    restart_user_unit() {
        local unit="$1"
        if unit_is_available "$unit"; then
            if systemctl --user restart "$unit"; then
                log "Restarted $unit"
            else
                warn "Could not restart $unit; inspect: systemctl --user status $unit"
            fi
        fi
    }
    enable_user_socket() {
        local unit="$1"
        if unit_is_available "$unit"; then
            if systemctl --user enable --now "$unit"; then
                log "Enabled $unit"
            else
                warn "Could not enable $unit; inspect: systemctl --user status $unit"
            fi
        fi
    }

    if [[ "$AUDIO_STACK" == "pipewire" ]]; then
        enable_user_socket pipewire.socket
        enable_user_socket pipewire-pulse.socket
        restart_user_unit pipewire.service
        restart_user_unit wireplumber.service
        restart_user_unit pipewire-pulse.service
        # Older packaged user sessions may have no socket units. In that case,
        # restarting the service units above is sufficient.
    else
        enable_user_socket pulseaudio.socket
        restart_user_unit pulseaudio.service
        if ! command -v pactl >/dev/null 2>&1 || ! pactl info >/dev/null 2>&1; then
            if command -v pulseaudio >/dev/null 2>&1; then
                pulseaudio --start >/dev/null 2>&1 || warn "PulseAudio did not start; inspect its user journal."
            fi
        fi
    fi
fi

if [[ "$CONTROL_CENTER_INSTALLED" -eq 1 ]]; then
    printf '\n'
    log "Installing and applying the automatic EasyEffects profile and PipeWire tuning..."
    if [[ "$AUDIO_STACK" == "pipewire" ]]; then
        if /usr/bin/python3 /usr/local/lib/flash-audio-control-center/flash_audio_control_center.py \
            --setup-automatic --stack pipewire --apply-profile dynamic --intensity 65 --latency balanced; then
            log "Installed and applied FLASH Dynamic EasyEffects profile; balanced latency and user-session recovery are enabled."
        else
            warn "Automatic profile or recovery setup did not complete. The control panel remains installed; rerun: flash-audio-control-center --setup-automatic --stack pipewire"
        fi
    else
        if /usr/bin/python3 /usr/local/lib/flash-audio-control-center/flash_audio_control_center.py \
            --setup-automatic --stack pulseaudio; then
            log "Enabled the PulseAudio user-session recovery service. EasyEffects/latency profiles require PipeWire and were not forced."
        else
            warn "PulseAudio recovery service setup did not complete; the control panel remains installed."
        fi
    fi
fi

sleep 3
printf '\n'
log "Post-repair audio inventory:"
if command -v lspci >/dev/null 2>&1; then
    lspci -nnk 2>/dev/null | grep -A3 -Ei 'audio device|multimedia audio controller|audio controller' || true
fi
if command -v aplay >/dev/null 2>&1; then
    aplay -l 2>&1 || true
fi

SINKS=""
if command -v pactl >/dev/null 2>&1; then
    SINKS="$(pactl list short sinks 2>/dev/null || true)"
fi
printf '\nOutput sinks after repair:\n'
if [[ -n "$SINKS" ]]; then
    printf '%s\n' "$SINKS"
else
    printf 'No output sinks are visible to the current desktop audio session.\n'
fi

if [[ -n "$SINKS" ]] && grep -Eiv 'auto_null|dummy|null_output' <<<"$SINKS" | grep -q .; then
    log "A non-dummy audio output sink is now visible. Check the desktop sound menu and select the intended speakers/headphones."
    log "Repair finished. No reboot is forced."
    exit 0
fi

if command -v aplay >/dev/null 2>&1 && aplay -l 2>&1 | grep -qE '^card [0-9]+'; then
    warn "ALSA now sees a hardware card, but the sound server has not exposed a real output sink. Inspect the sound-server journal and card profile."
    warn "Reboot once if Intel SOF firmware was newly installed: new firmware may not be picked up until the kernel probes the device again."
    exit 2
fi

warn "ALSA still reports no hardware sound cards. No ALSA hardware card is registered. This is a kernel-driver/firmware/hardware-enumeration problem, not an equalizer or PipeWire-only problem."
if [[ "$AUDIO_INTEL" -eq 1 ]]; then
    if should_apply_intel_avs_fallback; then
        warn "Intel hardware and the AVS probe call trace are present without an ALSA card. Applying the bundled, reversible AVS-to-legacy-HDA fallback."
        AVS_FIX_TMP="$(mktemp "${TMPDIR:-/tmp}/flash-intel-avs-audio-fix.XXXXXX.sh")"
        if curl --fail --location --silent --show-error --retry 3 \
            --connect-timeout 15 --max-time 180 --proto '=https' --tlsv1.2 \
            "$AVS_FIX_URL" --output "$AVS_FIX_TMP" &&
            grep -Fq "$AVS_FIX_MARKER" "$AVS_FIX_TMP" &&
            bash -n "$AVS_FIX_TMP"; then
            if bash "$AVS_FIX_TMP" --apply; then
                warn "A reboot is required before the Intel AVS fallback takes effect. After reboot, rerun this repair and check aplay -l."
                rm -f -- "$AVS_FIX_TMP"
                exit 2
            else
                warn "The Intel AVS fallback installer reported an error; no reboot was initiated."
            fi
        else
            warn "The Intel AVS fallback download or validation failed; no boot configuration was changed."
        fi
        rm -f -- "$AVS_FIX_TMP"
    else
        warn "Intel AVS probe failure was not confirmed (or the fallback is already active); no Intel boot settings were changed."
    fi
fi
if [[ "$NEW_INTEL_FIRMWARE" -eq 1 ]]; then
    warn "New Intel firmware was installed. Reboot once now, then run: aplay -l"
fi
warn "Check detected devices and driver bindings with: lspci -nnk | grep -A4 -i audio"
warn "Check kernel probe errors with: sudo dmesg | grep -Ei 'snd|sof|hda|audio|firmware' | tail -100"
warn "Check whether the firmware repository is enabled: https://www.kali.org/docs/general-use/kali-apt-sources/"
warn "If no audio controller appears in lspci/sysfs, check BIOS/UEFI onboard audio or VM audio-device passthrough. No dummy card will be created."
if command -v aplay >/dev/null 2>&1 && ! aplay -l 2>&1 | grep -qE '^card [0-9]+'; then
    warn "ALSA reports no playback cards. This points below PipeWire/PulseAudio: inspect the controller/driver/firmware, BIOS audio setting, or VM audio-device passthrough."
fi
warn "Run this diagnostic command and share its output for hardware-specific diagnosis: bash <(curl -fsSL $SCRIPT_URL) --diagnose"
warn "The script will not unload drivers, rewrite audio configuration, or pretend to repair missing hardware. No reboot is forced."
exit 2
