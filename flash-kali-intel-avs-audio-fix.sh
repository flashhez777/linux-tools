#!/usr/bin/env bash
# FLASH // Intel AVS audio recovery with reversible legacy-HDA fallback
# FLASH_KALI_INTEL_AVS_AUDIO_FIX_V1

set -Eeuo pipefail

readonly SCRIPT_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-intel-avs-audio-fix.sh"
readonly SCRIPT_MARKER="FLASH_KALI_INTEL_AVS_AUDIO_FIX_V1"
readonly APT_DPKG_LOCK_TIMEOUT_SECONDS=600
readonly APT_METADATA_LOCK_TIMEOUT_SECONDS=600
readonly APT_LOCK_RETRY_INTERVAL_SECONDS=5
readonly BACKUP_DIR="/var/backups/flash-kali-intel-avs-audio-fix"
readonly MODPROBE_CONF="/etc/modprobe.d/flash-intel-avs-audio-fix.conf"
readonly GRUB_FILE="/etc/default/grub"
readonly KERNEL_PARAM="snd_intel_dspcfg.dsp_driver=1"
readonly AVS_BLACKLIST_PARAM="module_blacklist=snd_soc_avs"
readonly CONTROL_CENTER_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash_audio_control_center.py"
readonly CONTROL_CENTER_MARKER="FLASH_AUDIO_CONTROL_CENTER_V1"

log()  { printf '[FLASH][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }

usage() {
    cat <<'USAGE'
FLASH // Intel AVS Audio Recovery

The supplied kernel log shows the Intel AVS PCI probe path:
  snd_intel_dsp_driver_probe
  avs_pci_probe [snd_soc_avs]

This utility installs Intel sound firmware and ALSA profiles, then applies
a reversible fallback for systems where the AVS driver fails during probe:
  - blacklist snd_soc_avs so it cannot claim the PCI audio controller
  - select legacy HDA with snd_intel_dspcfg.dsp_driver=1
  - install a Linux audio control panel and PipeWire-only EasyEffects/HRTF
    options when the desktop session supports them
  - report Dolby bitstream formats advertised by connected endpoints

The original GRUB and modprobe configuration is backed up and can be
restored with --rollback. Launch the panel with flash-audio-control-center.

The setting is applied at boot. Reboot after installation, then check:
  aplay -l
  cat /proc/asound/cards

Run from the logged-in Kali desktop session as your normal user, NOT sudo:

  tmp="$(mktemp)" && curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-intel-avs-audio-fix.sh -o "$tmp" && bash "$tmp"; flash_exit_code=$?; rm -f -- "$tmp"; exit "$flash_exit_code"

Read-only diagnostics:
  tmp="$(mktemp)" && curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-intel-avs-audio-fix.sh -o "$tmp" && bash "$tmp" --diagnose; flash_exit_code=$?; rm -f -- "$tmp"; exit "$flash_exit_code"

Rollback the FLASH settings:
  tmp="$(mktemp)" && curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-intel-avs-audio-fix.sh -o "$tmp" && bash "$tmp" --rollback; flash_exit_code=$?; rm -f -- "$tmp"; exit "$flash_exit_code"

Important:
  - The legacy-HDA fallback commonly restores speakers/headphones on affected
    Intel platforms, but may disable digital-microphone (DMIC) capture or DSP
    features. Test after reboot. Use --rollback to restore original settings.
  - Does not unload drivers, patch the kernel, flash firmware, switch
    PipeWire/PulseAudio, or automatically reboot.
  - Explicitly prevents the failing snd_soc_avs module from probing; the
    legacy HDA driver is selected instead. This can disable internal DMIC
    capture and DSP functions on some laptop models.
  - The uploaded log does not include the exact PCI audio device ID; this
    script therefore gates changes on detected Intel PCI audio hardware and
    the kernel's advertised dsp_driver parameter.
USAGE
}

fetch_file() {
    local url="$1" destination="$2"
    command -v curl >/dev/null 2>&1 || fail "curl is required. Install it with: sudo apt install curl"
    curl --fail --location --silent --show-error --retry 3 --retry-delay 2 \
        --connect-timeout 15 --max-time 180 --proto '=https' --tlsv1.2 \
        "$url" --output "$destination"
}

if [[ "${1:-}" == "--help" || "${1:-}" == "-h" ]]; then
    usage
    exit 0
fi

MODE="${1:---apply}"
[[ "$#" -le 1 ]] || fail "Unexpected arguments: $*"
case "$MODE" in
    --diagnose|--apply|--rollback) ;;
    --root-apply|--root-rollback) ;;
    *) fail "Unsupported option: $MODE" ;;
esac

if [[ "$MODE" == "--diagnose" ]]; then
    printf '\n========== SYSTEM ==========\n'
    if [[ -r /etc/os-release ]]; then
        # shellcheck disable=SC1091
        . /etc/os-release
        printf 'OS: %s\n' "${PRETTY_NAME:-unknown}"
    fi
    printf 'Kernel: %s\n' "$(uname -r)"
    printf '\n========== PCI AUDIO ==========\n'
    if command -v lspci >/dev/null 2>&1; then
        lspci -nnk | grep -A5 -B2 -Ei 'audio|multimedia' || true
    else
        warn "lspci is unavailable; install pciutils for PCI diagnostics."
    fi
    printf '\n========== INTEL DSP DRIVER PARAMETER ==========\n'
    if command -v modinfo >/dev/null 2>&1; then
        modinfo -p snd_intel_dspcfg 2>&1 | grep -E 'dsp_driver|^$' || true
    else
        warn "modinfo is unavailable."
    fi
    if [[ -r /sys/module/snd_intel_dspcfg/parameters/dsp_driver ]]; then
        printf 'Currently loaded dsp_driver value: '
        cat /sys/module/snd_intel_dspcfg/parameters/dsp_driver
    fi
    printf '\n========== EFFECTIVE BOOT PARAMETERS ==========\n'
    cat /proc/cmdline 2>/dev/null || true
    printf '\n========== AVS MODULE BLACKLISTS ==========\n'
    grep -RniE 'snd_soc_avs|snd-intel-dspcfg' /etc/modprobe.d /lib/modprobe.d 2>/dev/null || true
    printf '\n========== ALSA CARDS ==========\n'
    if [[ -r /proc/asound/cards ]]; then cat /proc/asound/cards; else printf 'No /proc/asound/cards\n'; fi
    printf '\n========== AVS / AUDIO KERNEL MESSAGES ==========\n'
    if command -v dmesg >/dev/null 2>&1; then
        dmesg -T 2>&1 | grep -B20 -A30 -Ei 'snd_soc_avs|avs_pci_probe|snd_intel_dsp|snd_hda|firmware.*(audio|intel)|audio.*firmware|BUG:|WARNING:|Oops:' | tail -180 || true
    fi
    printf '\n========== AVS FIRMWARE FILES ==========\n'
    for firmware_path in /usr/lib/firmware/intel/avs/skl/dsp_basefw.bin /lib/firmware/intel/avs/skl/dsp_basefw.bin /usr/lib/firmware/intel/avs/hda-generic-tplg.bin /lib/firmware/intel/avs/hda-generic-tplg.bin; do
        [[ -e "$firmware_path" ]] && ls -l "$firmware_path" || true
    done
    printf '\n========== AUDIO OUTPUT / DOLBY FORMATS ==========\n'
    if command -v pactl >/dev/null 2>&1; then
        pactl list sinks 2>/dev/null | grep -Ei -C2 'formats:|ac-?3|e-?ac-?3|truehd|dolby atmos' | head -100 || true
    else
        warn "pactl is unavailable; pulseaudio-utils provides endpoint format reporting."
    fi
    printf '\n========== AUDIO ENHANCEMENT COMPONENTS ==========\n'
    dpkg-query -W easyeffects lsp-plugins-lv2 libmysofa1 python3-tk pulseaudio-utils pavucontrol 2>/dev/null || true
    [[ -x /usr/local/bin/flash-audio-control-center ]] && printf 'Control panel: /usr/local/bin/flash-audio-control-center\n' || true
    printf '\n========== INSTALLED INTEL SOUND FIRMWARE ==========\n'
    dpkg-query -W firmware-intel-sound firmware-sof-signed alsa-utils alsa-ucm-conf 2>/dev/null || true
    exit 0
fi

if [[ "$MODE" == "--apply" || "$MODE" == "--rollback" ]]; then
    [[ "$EUID" -ne 0 ]] || fail "Run this command as your normal desktop user, not sudo."
    command -v sudo >/dev/null 2>&1 || fail "sudo is required for system packages and boot configuration."
    TEMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/flash-intel-avs-audio.XXXXXX")"
    cleanup() { rm -rf -- "$TEMP_DIR"; }
    trap cleanup EXIT

    DOWNLOADED_SCRIPT="$TEMP_DIR/flash-kali-intel-avs-audio-fix.sh"
    log "Downloading the latest FLASH Intel AVS audio fix..."
    fetch_file "$SCRIPT_URL" "$DOWNLOADED_SCRIPT"
    [[ -s "$DOWNLOADED_SCRIPT" ]] || fail "Downloaded script is empty."
    grep -Fq "$SCRIPT_MARKER" "$DOWNLOADED_SCRIPT" || fail "Downloaded file failed its identity check."
    bash -n "$DOWNLOADED_SCRIPT" || fail "Downloaded script failed Bash syntax validation."

    log "Requesting administrator authentication..."
    sudo -v
    ROOT_MODE="--root-apply"
    [[ "$MODE" == "--rollback" ]] && ROOT_MODE="--root-rollback"
    AUDIO_PIPEWIRE=0
    if command -v pactl >/dev/null 2>&1 && pactl info 2>/dev/null | grep -qi PipeWire; then
        AUDIO_PIPEWIRE=1
    elif systemctl --user is-active --quiet pipewire.service 2>/dev/null; then
        AUDIO_PIPEWIRE=1
    fi
    sudo env FLASH_AVS_AUDIO_USER="${USER:-}" FLASH_AVS_AUDIO_PIPEWIRE="$AUDIO_PIPEWIRE" bash "$DOWNLOADED_SCRIPT" "$ROOT_MODE"
    exit $?
fi

[[ "$EUID" -eq 0 ]] || fail "Internal error: root mode must run under sudo."
[[ "$MODE" == "--root-apply" || "$MODE" == "--root-rollback" ]] || fail "Invalid internal mode."
[[ "${FLASH_AVS_AUDIO_PIPEWIRE:-0}" =~ ^[01]$ ]] || fail "Invalid PipeWire session-detection state."
[[ -r /etc/os-release ]] || fail "Cannot identify the operating system."
# shellcheck disable=SC1091
. /etc/os-release
case "${ID:-}" in
    kali|debian|ubuntu) ;;
    *)
        case " ${ID_LIKE:-} " in
            *" debian "*) ;;
            *) fail "This fix supports Kali and Debian-family systems. Detected: ${PRETTY_NAME:-unknown}." ;;
        esac
        ;;
esac

if [[ "$MODE" == "--root-rollback" ]]; then
    [[ -d "$BACKUP_DIR" && -f "$BACKUP_DIR/state" ]] || fail "No FLASH backup state exists; there is nothing to roll back."
    log "Restoring the original Intel audio configuration..."
    if [[ -f "$BACKUP_DIR/grub.original" ]]; then
        cp -a -- "$BACKUP_DIR/grub.original" "$GRUB_FILE"
    elif [[ -f "$BACKUP_DIR/grub.was_absent" ]]; then
        rm -f -- "$GRUB_FILE"
    else
        fail "The original GRUB backup is missing; refusing an incomplete rollback."
    fi

    if [[ -f "$BACKUP_DIR/modprobe.original" ]]; then
        cp -a -- "$BACKUP_DIR/modprobe.original" "$MODPROBE_CONF"
    elif [[ -f "$BACKUP_DIR/modprobe.was_absent" ]]; then
        rm -f -- "$MODPROBE_CONF"
    else
        fail "The original modprobe backup is missing; refusing an incomplete rollback."
    fi

    update-initramfs -u -k all || fail "Original configuration restored, but initramfs regeneration failed. Fix initramfs-tools before rebooting."
    update-grub || fail "Original configuration restored, but GRUB regeneration failed. Inspect /etc/default/grub before rebooting."
    rm -rf -- "$BACKUP_DIR"
    log "Rollback complete. Reboot to return to the original automatic Intel DSP driver selection."
    exit 0
fi

command -v modinfo >/dev/null 2>&1 || fail "modinfo is required. Install kmod."
command -v apt-get >/dev/null 2>&1 || fail "apt-get is missing."
command -v apt-cache >/dev/null 2>&1 || fail "apt-cache is missing."
command -v update-initramfs >/dev/null 2>&1 || fail "update-initramfs is missing; install initramfs-tools."
command -v update-grub >/dev/null 2>&1 || fail "update-grub is missing. This automated persistent fix currently requires GRUB."

DSP_PARAMS="$(modinfo -p snd_intel_dspcfg 2>/dev/null || true)"
grep -qE '^dsp_driver:' <<<"$DSP_PARAMS" || fail "The running kernel does not advertise snd_intel_dspcfg.dsp_driver. No boot changes were made."

INTEL_AUDIO_DEVICES=()
for device in /sys/bus/pci/devices/*; do
    [[ -r "$device/vendor" && -r "$device/class" && -r "$device/device" ]] || continue
    vendor="$(<"$device/vendor")"
    class="$(<"$device/class")"
    device_id="$(<"$device/device")"
    [[ "$vendor" == "0x8086" ]] || continue
    [[ "$class" == 0x0401* || "$class" == 0x0403* ]] || continue
    INTEL_AUDIO_DEVICES+=("${device##*/} [8086:${device_id#0x}] class=$class")
done

if (( ${#INTEL_AUDIO_DEVICES[@]} == 0 )); then
    fail "No Intel PCI audio controller was detected in sysfs. No boot changes were made; run --diagnose and inspect lspci."
fi

log "Detected Intel PCI audio controller(s):"
printf '  %s\n' "${INTEL_AUDIO_DEVICES[@]}"
log "The uploaded diagnostic includes the snd_soc_avs / avs_pci_probe path."
warn "This repair explicitly blocks snd_soc_avs and selects legacy HDA. Internal digital-microphone capture and DSP features may be unavailable."

if [[ -d "$BACKUP_DIR" ]]; then
    [[ -f "$BACKUP_DIR/state" ]] || fail "An unrecognized backup directory already exists at $BACKUP_DIR; inspect it manually. No files were changed."
    grep -qx "FLASH Intel AVS audio fallback backup version 1" "$BACKUP_DIR/state" || fail "The existing backup state is not recognized. No files were changed."
    { [[ -f "$BACKUP_DIR/grub.original" ]] || [[ -f "$BACKUP_DIR/grub.was_absent" ]]; } || fail "The original GRUB backup is incomplete; refusing to overwrite it."
    { [[ -f "$BACKUP_DIR/modprobe.original" ]] || [[ -f "$BACKUP_DIR/modprobe.was_absent" ]]; } || fail "The original modprobe backup is incomplete; refusing to overwrite it."
    log "Preserving original settings from earlier FLASH installation at $BACKUP_DIR."
fi

run_apt_update() {
    local update_log started elapsed
    update_log="$(mktemp "${TMPDIR:-/tmp}/flash-avs-audio-apt-update.XXXXXX")"
    started=$SECONDS
    while true; do
        if apt-get \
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

log "Refreshing APT metadata. No full system upgrade will be run."
if ! run_apt_update; then
    fail "APT metadata refresh failed or the APT lists lock wait expired. Check Kali repositories; Never delete package-manager lock files."
fi

package_available() {
    local candidate
    candidate="$(apt-cache policy "$1" 2>/dev/null | awk '/Candidate:/ {print $2; exit}')"
    [[ -n "$candidate" && "$candidate" != "(none)" ]]
}

PACKAGES=(alsa-utils alsa-ucm-conf)
OPTIONAL_PACKAGES=(pulseaudio-utils pavucontrol python3-tk)
if [[ "$FLASH_AVS_AUDIO_PIPEWIRE" -eq 1 ]]; then
    log "PipeWire desktop detected; adding Linux-native enhancement and HRTF components."
    OPTIONAL_PACKAGES+=(easyeffects lsp-plugins-lv2 libmysofa1)
else
    warn "PipeWire was not detected. The existing sound server will be preserved; EasyEffects profiles and HRTF virtualization require PipeWire."
fi
for firmware_package in firmware-intel-sound firmware-sof-signed; do
    if package_available "$firmware_package"; then
        PACKAGES+=("$firmware_package")
    else
        warn "$firmware_package has no APT candidate. Check Kali's non-free-firmware repository component."
        warn "Kali APT source guidance: https://www.kali.org/docs/general-use/kali-apt-sources/"
    fi
done

for package in alsa-utils alsa-ucm-conf; do
    package_available "$package" || fail "Required package '$package' is unavailable from configured repositories."
done
for package in "${OPTIONAL_PACKAGES[@]}"; do
    if package_available "$package"; then
        PACKAGES+=("$package")
    else
        warn "Optional audio component '$package' is unavailable; skipping it."
    fi
done

log "Installing ALSA/firmware and available audio-control components: ${PACKAGES[*]}"
if ! DEBIAN_FRONTEND=noninteractive apt-get \
    -o "DPkg::Lock::Timeout=$APT_DPKG_LOCK_TIMEOUT_SECONDS" \
    install -y --no-install-recommends "${PACKAGES[@]}"; then
    fail "APT package installation failed. No driver override has been applied."
fi

# Install the unprivileged user-session audio panel. A missing optional GUI
# dependency must never block the underlying kernel audio repair.
if command -v python3 >/dev/null 2>&1 && python3 -c 'import tkinter' >/dev/null 2>&1; then
    CONTROL_CENTER_TMP="$(mktemp "${TMPDIR:-/tmp}/flash-audio-control-center.XXXXXX.py")"
    if fetch_file "$CONTROL_CENTER_URL" "$CONTROL_CENTER_TMP" && grep -Fq "$CONTROL_CENTER_MARKER" "$CONTROL_CENTER_TMP" && python3 -c 'import pathlib,sys; compile(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"), sys.argv[1], "exec")' "$CONTROL_CENTER_TMP"; then
        install -d -m 0755 /usr/local/lib/flash-audio-control-center /usr/share/flash-audio-control-center/presets /usr/share/applications
        install -m 0644 "$CONTROL_CENTER_TMP" /usr/local/lib/flash-audio-control-center/flash_audio_control_center.py
        cat > /usr/local/bin/flash-audio-control-center <<'FLASH_LAUNCHER'
#!/bin/sh
exec /usr/bin/python3 /usr/local/lib/flash-audio-control-center/flash_audio_control_center.py "$@"
FLASH_LAUNCHER
        chmod 0755 /usr/local/bin/flash-audio-control-center
        cat > /usr/share/applications/flash-audio-control-center.desktop <<'FLASH_DESKTOP'
[Desktop Entry]
Type=Application
Name=FLASH Audio Control Center
Comment=Audio devices, dynamic enhancement, HRTF surround and Dolby format status
Exec=/usr/local/bin/flash-audio-control-center
Icon=audio-card
Terminal=false
Categories=Settings;AudioVideo;
FLASH_DESKTOP
        chmod 0644 /usr/share/applications/flash-audio-control-center.desktop
        log "Installed FLASH Audio Control Center and desktop launcher."
    else
        warn "Audio control panel download or Python validation failed; continuing with the kernel audio repair."
    fi
    rm -f -- "$CONTROL_CENTER_TMP"
else
    warn "Tkinter is unavailable; the kernel audio repair will continue without the graphical audio control panel."
fi
if [[ ! -d "$BACKUP_DIR" ]]; then
    mkdir -p -- "$BACKUP_DIR"
    chmod 0700 "$BACKUP_DIR"
    if [[ -e "$GRUB_FILE" ]]; then
        cp -a -- "$GRUB_FILE" "$BACKUP_DIR/grub.original"
    else
        touch "$BACKUP_DIR/grub.was_absent"
    fi
    if [[ -e "$MODPROBE_CONF" ]]; then
        cp -a -- "$MODPROBE_CONF" "$BACKUP_DIR/modprobe.original"
    else
        touch "$BACKUP_DIR/modprobe.was_absent"
    fi
    printf 'FLASH Intel AVS audio fallback backup version 1\n' > "$BACKUP_DIR/state"
    chmod 0600 "$BACKUP_DIR"/*
fi

log "Writing reversible modprobe configuration..."
install -d -m 0755 /etc/modprobe.d
cat > "$MODPROBE_CONF" <<'MODPROBE'
# FLASH Intel AVS audio recovery.
# Prevent the failing AVS module from claiming the Intel PCI audio controller.
blacklist snd_soc_avs
# Prefer legacy HDA for Intel DSP devices; reversible with the FLASH rollback command.
options snd-intel-dspcfg dsp_driver=1
MODPROBE
chmod 0644 "$MODPROBE_CONF"

log "Adding legacy-HDA selection and AVS module blacklist to GRUB..."
if ! grep -Fq "$KERNEL_PARAM" "$GRUB_FILE"; then
    cat >> "$GRUB_FILE" <<'GRUB'

# FLASH Intel AVS audio recovery (remove with flash-kali-intel-avs-audio-fix.sh --rollback).
GRUB_CMDLINE_LINUX_DEFAULT="${GRUB_CMDLINE_LINUX_DEFAULT} snd_intel_dspcfg.dsp_driver=1"
GRUB
fi
if ! grep -Fq "$AVS_BLACKLIST_PARAM" "$GRUB_FILE"; then
    cat >> "$GRUB_FILE" <<'GRUB'

# Prevent the failing AVS driver from claiming the PCI audio controller.
GRUB_CMDLINE_LINUX_DEFAULT="${GRUB_CMDLINE_LINUX_DEFAULT} module_blacklist=snd_soc_avs"
GRUB
fi

if ! bash -n "$GRUB_FILE"; then
    warn "GRUB defaults syntax check failed. Restoring original boot configuration."
    [[ -f "$BACKUP_DIR/grub.original" ]] && cp -a "$BACKUP_DIR/grub.original" "$GRUB_FILE" || rm -f "$GRUB_FILE"
    [[ -f "$BACKUP_DIR/modprobe.original" ]] && cp -a "$BACKUP_DIR/modprobe.original" "$MODPROBE_CONF" || rm -f "$MODPROBE_CONF"
    rm -rf -- "$BACKUP_DIR"
    fail "Invalid GRUB defaults; original configuration restored."
fi

log "Regenerating initramfs so the Intel DSP driver option is available during early boot..."
if ! update-initramfs -u -k all; then
    warn "initramfs regeneration failed. Restoring original configuration."
    [[ -f "$BACKUP_DIR/grub.original" ]] && cp -a "$BACKUP_DIR/grub.original" "$GRUB_FILE" || rm -f "$GRUB_FILE"
    [[ -f "$BACKUP_DIR/modprobe.original" ]] && cp -a "$BACKUP_DIR/modprobe.original" "$MODPROBE_CONF" || rm -f "$MODPROBE_CONF"
    update-initramfs -u -k all || true
    update-grub || true
    rm -rf -- "$BACKUP_DIR"
    fail "Could not rebuild initramfs; original settings were restored."
fi

log "Regenerating GRUB boot entries..."
if ! update-grub; then
    warn "GRUB regeneration failed. Restoring original configuration."
    [[ -f "$BACKUP_DIR/grub.original" ]] && cp -a "$BACKUP_DIR/grub.original" "$GRUB_FILE" || rm -f "$GRUB_FILE"
    [[ -f "$BACKUP_DIR/modprobe.original" ]] && cp -a "$BACKUP_DIR/modprobe.original" "$MODPROBE_CONF" || rm -f "$MODPROBE_CONF"
    update-initramfs -u -k all || true
    update-grub || true
    rm -rf -- "$BACKUP_DIR"
    fail "Could not regenerate GRUB; original settings were restored."
fi

log "Intel AVS blacklist and legacy-HDA fallback configured."
printf '\n'
printf 'NEXT STEPS\n'
printf '  1. Reboot: sudo reboot\n'
printf '  2. Check cards: aplay -l\n'
printf '  3. Check ALSA: cat /proc/asound/cards\n'
printf '  4. Confirm boot options: cat /proc/cmdline\n'
printf '  5. Confirm driver: lspci -nnk | grep -A5 -B2 -i audio\n'
printf '  6. Open audio panel: flash-audio-control-center\n'
printf '\n'
warn "A reboot is required before the AVS blacklist and legacy-HDA selection take effect."
warn "The fallback may affect digital-microphone capture and DSP functions."
if [[ "$FLASH_AVS_AUDIO_PIPEWIRE" -eq 1 ]]; then
    log "PipeWire enhancement profiles and optional SOFA HRTF support were installed when repository packages were available."
    log "The control panel reports endpoint Dolby formats; passthrough depends on the receiver, connection and playback application."
else
    warn "No PipeWire desktop session was detected; advanced EasyEffects/HRTF profiles were not installed."
fi
log "Original settings are backed up in: $BACKUP_DIR"
log "To undo the FLASH changes later, run this script with --rollback."
