#!/data/data/com.termux/files/usr/bin/bash
# FLASH Android 11 Termux Tuner
# Conservative, reversible tuning. Does not root the device, unlock a bootloader,
# change CPU governors/voltages/thermal limits, disable packages, or delete user data.

set -uo pipefail

APP_NAME='FLASH Android 11 Termux Tuner'
VERSION='1.0.0'
BACKUP_DIR="${HOME:-/data/data/com.termux/files/home}/.local/share/flash-android11-tuner"
ANIMATION_BACKUP="$BACKUP_DIR/animation-scales.tsv"
ANIMATION_SCALE='0.5'
MODE='auto'
PRIV_MODE='none'
WARNINGS=0

info() { printf '\033[1;36m[INFO]\033[0m %s\n' "$*"; }
ok()   { printf '\033[1;32m[ OK ]\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m[WARN]\033[0m %s\n' "$*"; WARNINGS=$((WARNINGS + 1)); }
err()  { printf '\033[1;31m[ERROR]\033[0m %s\n' "$*" >&2; }
line() { printf '%s\n' '----------------------------------------------------------------'; }

usage() {
    cat <<USAGE
$APP_NAME v$VERSION

Usage:
  bash flash-android11-termux-tuner.sh [option]

Options:
  --auto                 Run safe maintenance and available tuning (default).
  --interactive          Open the interactive menu.
  --report               Print a read-only hardware / Android report.
  --restore              Restore previously backed-up Android animation values.
  --adb-guide            Open Developer options and show safe ADB/Shizuku guidance.
  --animation-scale N    Set UI animation scale: 0, 0.5, or 1 (default: 0.5).
  --help                 Show this help.

Privilege modes:
  Termux user  : package maintenance, cache cleanup, diagnostics.
  Root (su)    : the same plus reversible Android UI animation settings.
  Shizuku/rish : shell-level animation settings when rish is authorized.

The script never attempts to exploit Android, silently unlock a bootloader,
self-grant root, or enable unauthenticated ADB.
USAGE
}

getprop_value() {
    local value='unknown'
    if command -v getprop >/dev/null 2>&1; then
        value="$(getprop "$1" 2>/dev/null || true)"
    fi
    printf '%s' "${value:-unknown}"
}

is_numeric_scale() {
    case "$1" in 0|0.5|1) return 0 ;; *) return 1 ;; esac
}

run_privileged() {
    local command_text="$1"
    case "$PRIV_MODE" in
        root)
            if [[ "$(id -u 2>/dev/null || echo 99999)" == '0' ]]; then
                bash -c "$command_text"
            else
                su -c "$command_text"
            fi
            ;;
        shizuku)
            rish -c "$command_text"
            ;;
        *)
            return 126
            ;;
    esac
}

detect_privileges() {
    local uid='99999' result=''
    uid="$(id -u 2>/dev/null || echo 99999)"
    if [[ "$uid" == '0' ]]; then
        PRIV_MODE='root'
        ok 'Running with root UID.'
        return 0
    fi

    # su may display the normal Magisk/SuperSU authorization prompt.
    if command -v su >/dev/null 2>&1; then
        result="$(su -c 'id -u' 2>/dev/null | tail -n 1 || true)"
        if [[ "$result" == '0' ]]; then
            PRIV_MODE='root'
            ok 'Root access was authorized.'
            return 0
        fi
    fi

    # Shizuku's rish provides Android shell privileges without device root.
    if command -v rish >/dev/null 2>&1; then
        result="$(rish -c 'id -u' 2>/dev/null | tail -n 1 || true)"
        if [[ "$result" == '2000' || "$result" == '0' ]]; then
            PRIV_MODE='shizuku'
            ok 'Authorized Shizuku shell access detected.'
            return 0
        fi
    fi

    PRIV_MODE='none'
    info 'No root or Shizuku shell permission detected; continuing in non-root mode.'
    return 1
}

show_report() {
    local cpu_count='unknown' cpu_name='unknown' governor='not exposed'
    local total_kb='' avail_kb='' temp_count=0 f raw
    line
    printf '%s — DEVICE REPORT\n' "$APP_NAME"
    line
    printf 'Manufacturer : %s\n' "$(getprop_value ro.product.manufacturer)"
    printf 'Model        : %s\n' "$(getprop_value ro.product.model)"
    printf 'Device       : %s\n' "$(getprop_value ro.product.device)"
    printf 'Android      : %s (API %s)\n' \
        "$(getprop_value ro.build.version.release)" "$(getprop_value ro.build.version.sdk)"
    printf 'Security patch: %s\n' "$(getprop_value ro.build.version.security_patch)"
    printf 'SoC          : %s\n' "$(getprop_value ro.soc.model)"
    printf 'ABI          : %s\n' "$(getprop_value ro.product.cpu.abi)"
    printf 'Kernel       : %s\n' "$(uname -sr 2>/dev/null || echo unknown)"
    printf 'Uptime       : %s\n' "$(cut -d. -f1 /proc/uptime 2>/dev/null || echo unknown) seconds"

    cpu_count="$(getconf _NPROCESSORS_ONLN 2>/dev/null || grep -c '^processor' /proc/cpuinfo 2>/dev/null || echo unknown)"
    cpu_name="$(awk -F ': ' '/^(Hardware|model name|Processor)[[:space:]]*:/ {print $2; exit}' /proc/cpuinfo 2>/dev/null || true)"
    printf 'CPU cores    : %s\n' "$cpu_count"
    printf 'CPU model    : %s\n' "${cpu_name:-not exposed}"

    line
    printf 'MEMORY\n'
    if [[ -r /proc/meminfo ]]; then
        total_kb="$(awk '/^MemTotal:/ {print $2}' /proc/meminfo)"
        avail_kb="$(awk '/^MemAvailable:/ {print $2}' /proc/meminfo)"
        if [[ "$total_kb" =~ ^[0-9]+$ && "$avail_kb" =~ ^[0-9]+$ && "$total_kb" -gt 0 ]]; then
            awk -v t="$total_kb" -v a="$avail_kb" 'BEGIN {u=t-a; printf "RAM total     : %.0f MiB\nRAM available : %.0f MiB\nRAM used      : %.0f MiB (%.1f%%)\n", t/1024, a/1024, u/1024, (u/t)*100}'
        else
            printf 'RAM data      : partially unavailable\n'
        fi
    else
        printf 'RAM data      : unavailable\n'
    fi

    line
    printf 'STORAGE\n'
    df -h "$HOME" 2>/dev/null | awk 'NR <= 2 {print}' || true

    line
    printf 'CPU FREQUENCY / GOVERNOR (READ-ONLY)\n'
    for f in /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor; do
        if [[ -r "$f" ]]; then governor="$(cat "$f" 2>/dev/null || echo unknown)"; fi
    done
    printf 'Governor     : %s\n' "$governor"
    if [[ -r /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq ]]; then
        printf 'CPU0 freq    : %s kHz\n' "$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq 2>/dev/null || echo unknown)"
    else
        printf 'CPU0 freq    : not exposed to Termux\n'
    fi

    line
    printf 'THERMAL SENSORS (READ-ONLY; KERNEL LABELS MAY BE GENERIC)\n'
    for f in /sys/class/thermal/thermal_zone[0-9]*/temp; do
        [[ -r "$f" ]] || continue
        raw="$(cat "$f" 2>/dev/null || true)"
        [[ "$raw" =~ ^-?[0-9]+$ ]] || continue
        printf '%s: ' "${f%/temp}"
        if (( raw > 1000 || raw < -1000 )); then
            awk -v t="$raw" 'BEGIN {printf "%.1f °C\n", t/1000}'
        else
            printf '%s (raw kernel units)\n' "$raw"
        fi
        temp_count=$((temp_count + 1))
        [[ "$temp_count" -ge 8 ]] && break
    done
    [[ "$temp_count" -gt 0 ]] || printf 'Thermal data : not exposed to Termux\n'

    line
    printf 'PRIVILEGE MODE: %s\n' "$PRIV_MODE"
    printf 'ADB status     : %s\n' "$(getprop_value service.adb.tcp.port)"
    printf '\n'
}

safe_termux_maintenance() {
    line
    printf 'TERMUX PACKAGE / CACHE MAINTENANCE\n'
    line
    if ! command -v pkg >/dev/null 2>&1; then
        warn 'pkg is not available; skipping package maintenance.'
        return 1
    fi
    info 'Refreshing Termux package indexes...'
    if ! pkg update -y; then
        warn 'pkg update failed; check the Termux repository/network and continue reviewing the report.'
        return 1
    fi
    info 'Upgrading installed Termux packages...'
    if ! pkg upgrade -y; then
        warn 'pkg upgrade did not complete successfully.'
    else
        ok 'Termux packages are up to date.'
    fi

    if command -v apt >/dev/null 2>&1; then
        info 'Cleaning APT-managed downloaded archives only...'
        if apt clean; then ok 'APT package cache cleaned.'; else warn 'APT cache cleanup reported an error.'; fi
    fi
    info 'No photos, downloads, app data, Android packages, or system files were deleted.'
}

backup_animation_values() {
    local key value tmp_file
    mkdir -p "$BACKUP_DIR" || return 1
    chmod 700 "$BACKUP_DIR" 2>/dev/null || true
    if [[ -s "$ANIMATION_BACKUP" ]]; then
        info "Preserving existing original-settings backup: $ANIMATION_BACKUP"
        return 0
    fi

    tmp_file="${ANIMATION_BACKUP}.tmp.$$"
    : > "$tmp_file" || return 1
    chmod 600 "$tmp_file" 2>/dev/null || true
    for key in window_animation_scale transition_animation_scale animator_duration_scale; do
        value="$(run_privileged "settings get global $key" 2>/dev/null | tr -d '\r' | tail -n 1 || true)"
        [[ -n "$value" ]] || value='null'
        printf '%s\t%s\n' "$key" "$value" >> "$tmp_file"
    done
    mv -f -- "$tmp_file" "$ANIMATION_BACKUP" || return 1
    ok 'Original animation values backed up.'
}

restore_animation_values_internal() {
    local key value failed=0
    [[ -s "$ANIMATION_BACKUP" ]] || { warn 'No saved animation backup exists.'; return 1; }
    while IFS=$'\t' read -r key value; do
        case "$key" in
            window_animation_scale|transition_animation_scale|animator_duration_scale) ;;
            *) continue ;;
        esac
        if [[ "$value" == 'null' || -z "$value" ]]; then
            run_privileged "settings delete global $key" >/dev/null 2>&1 || failed=1
        elif [[ "$value" =~ ^[0-9]+([.][0-9]+)?$ ]]; then
            run_privileged "settings put global $key $value" >/dev/null 2>&1 || failed=1
        else
            warn "Ignoring invalid saved value for $key."
            failed=1
        fi
    done < "$ANIMATION_BACKUP"
    if [[ "$failed" -eq 0 ]]; then
        rm -f -- "$ANIMATION_BACKUP"
        ok 'Original Android animation values restored.'
        return 0
    fi
    err 'Some values could not be restored; the backup has been retained.'
    return 1
}

apply_animation_tuning() {
    local scale="$1" key failed=0
    if ! is_numeric_scale "$scale"; then
        err 'Animation scale must be 0, 0.5, or 1.'
        return 2
    fi
    if [[ "$PRIV_MODE" == 'none' ]]; then
        warn 'Android global animation settings need root or an authorized Shizuku shell.'
        info 'Non-root tuning still completed for Termux. Use --adb-guide for the supported setup path.'
        return 1
    fi
    command -v settings >/dev/null 2>&1 || { err 'Android settings command is unavailable.'; return 1; }

    backup_animation_values || { err 'Could not back up current animation settings; no change was made.'; return 1; }
    info "Applying reversible Android UI animation scale ${scale}..."
    for key in window_animation_scale transition_animation_scale animator_duration_scale; do
        if ! run_privileged "settings put global $key $scale" >/dev/null 2>&1; then
            err "Could not set $key; attempting to restore the original settings."
            restore_animation_values_internal || true
            return 1
        fi
    done
    ok 'Android UI animation settings updated.'
    info 'This changes UI animation duration only; it does not increase CPU/GPU or game performance.'
}

restore_animation_values() {
    line
    printf 'RESTORE ORIGINAL ANDROID SETTINGS\n'
    line
    if [[ "$PRIV_MODE" == 'none' ]]; then
        err 'Root or an authorized Shizuku shell is required to restore the saved global settings.'
        return 1
    fi
    restore_animation_values_internal
}

open_developer_options() {
    line
    printf 'ADB / SHIZUKU SETUP\n'
    line
    cat <<'GUIDE'
Android will not allow an ordinary Termux app to silently enable ADB,
authorize a computer, or grant itself root.

To enable authenticated ADB access on Android 11:
  1. Open Settings > About phone; tap Build number seven times if needed.
  2. Open Settings > System > Developer options.
  3. Enable Wireless debugging (keep it on a trusted private network only).
  4. Use the Android Wireless debugging Pair device screen and pair from
     your authorized ADB client using the displayed pairing address and code.
  5. Disable Wireless debugging when finished if you do not need it.

For shell-level tuning without rooting, Shizuku can expose ADB shell privileges
through its rish client after you explicitly start/authorize it. This script
uses rish only when it is installed and authorization succeeds.

Important:
  - ADB shell UID is not root. Production Android builds commonly reject `adb root`.
  - Bootloader unlocking is manufacturer/model-specific and usually factory-resets
    the device. Follow the device maker's official procedure and back up first.
  - This script does not bypass bootloader locks, FRP, screen locks, OEM security,
    ADB pairing, or root authorization.
GUIDE
    if command -v am >/dev/null 2>&1; then
        info 'Opening Android Developer options...'
        am start -a android.settings.APPLICATION_DEVELOPMENT_SETTINGS >/dev/null 2>&1 || \
            am start -a android.settings.SETTINGS >/dev/null 2>&1 || true
    else
        warn 'Could not open Settings automatically; navigate there manually.'
    fi
}

show_guidance() {
    cat <<'GUIDE'
SAFE ANDROID PERFORMANCE GUIDANCE

- Keep 10–15% of storage free where practical.
- Remove apps you recognize and no longer use through Android Settings.
- Review battery usage before restricting background apps; messaging, alarms,
  accessibility, VPN, backup, and device-management apps may need background access.
- Use the manufacturer's built-in performance/battery modes where available.
- Keep system updates and Google Play system updates current.
- Do not force a CPU governor, alter voltage, raise thermal limits, or write to
  undocumented /sys nodes. Those controls are kernel- and device-specific.
- Do not use "Disable HW overlays", "Force GPU rendering", or aggressive
  background-process limits as universal performance tweaks; they can worsen
  battery life, compatibility, or stability.
GUIDE
}

auto_tune() {
    line
    printf '%s — AUTOMATIC SAFE TUNE\n' "$APP_NAME"
    line
    detect_privileges || true
    show_report
    safe_termux_maintenance || true
    apply_animation_tuning "$ANIMATION_SCALE" || true
    line
    if [[ "$PRIV_MODE" == 'root' ]]; then
        ok 'Run completed in ROOT mode (only reversible, allowlisted setting writes).'
    elif [[ "$PRIV_MODE" == 'shizuku' ]]; then
        ok 'Run completed in SHIZUKU shell mode (only reversible, allowlisted setting writes).'
    else
        ok 'Run completed in NON-ROOT mode (Termux maintenance and diagnostics).'
        info 'Android-wide tuning remains restricted until the user grants root or Shizuku shell access.'
    fi
    [[ "$WARNINGS" -eq 0 ]] || info "Completed with $WARNINGS warning(s); review messages above."
    printf '\n'
}

interactive_menu() {
    local choice
    while true; do
        line
        printf '%s v%s\n' "$APP_NAME" "$VERSION"
        printf 'Privilege mode: %s\n' "$PRIV_MODE"
        line
        printf '  1) Run automatic safe tune\n'
        printf '  2) Device / RAM / storage / thermal report\n'
        printf '  3) Apply Android UI animation scale\n'
        printf '  4) Restore original animation settings\n'
        printf '  5) Open ADB / Shizuku setup guidance\n'
        printf '  6) Safe Android performance guidance\n'
        printf '  0) Exit\n'
        printf '\nSelect: '
        read -r choice || break
        case "$choice" in
            1) auto_tune ;;
            2) show_report ;;
            3) printf 'Animation scale [0.5]: '; read -r ANIMATION_SCALE || ANIMATION_SCALE='0.5'; ANIMATION_SCALE="${ANIMATION_SCALE:-0.5}"; apply_animation_tuning "$ANIMATION_SCALE" || true ;;
            4) restore_animation_values || true ;;
            5) open_developer_options ;;
            6) show_guidance ;;
            0) break ;;
            *) warn 'Invalid selection.' ;;
        esac
        printf '\nPress Enter to continue...'
        read -r _ || true
    done
}

main() {
    local arg
    while (($#)); do
        arg="$1"
        case "$arg" in
            --auto) MODE='auto' ;;
            --interactive) MODE='interactive' ;;
            --report) MODE='report' ;;
            --restore) MODE='restore' ;;
            --adb-guide) MODE='adb-guide' ;;
            --animation-scale)
                shift
                (($#)) || { err '--animation-scale requires a value.'; return 2; }
                ANIMATION_SCALE="$1"
                ;;
            --animation-scale=*) ANIMATION_SCALE="${arg#*=}" ;;
            --help|-h) usage; return 0 ;;
            *) err "Unknown option: $arg"; usage; return 2 ;;
        esac
        shift
    done

    if [[ -z "${PREFIX:-}" || ! -x "${PREFIX}/bin/pkg" ]]; then
        err 'This script must run inside Termux. Open Termux and run it there.'
        return 1
    fi
    if [[ "$(getprop_value ro.build.version.sdk)" != 'unknown' && "$(getprop_value ro.build.version.sdk)" -lt 30 ]]; then
        warn 'This device reports an Android API level below 30; the script will still use conservative Termux-only maintenance.'
    fi

    case "$MODE" in
        auto) auto_tune ;;
        interactive) detect_privileges || true; interactive_menu ;;
        report) detect_privileges || true; show_report ;;
        restore) detect_privileges || true; restore_animation_values ;;
        adb-guide) open_developer_options ;;
        *) err 'Internal mode error.'; return 2 ;;
    esac
}

main "$@"