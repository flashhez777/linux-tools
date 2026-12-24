#!/usr/bin/env bash
# FLASH_KALI_ANIMATED_WALLPAPER_V1
# FLASH Fallen Angelcore Mono grayscale motion layer, generated locally from its 4K SVG.
set -Eeuo pipefail

VERSION="1.0.0"
INSTALL_ID="FLASH_KALI_ANIMATED_WALLPAPER_V1"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
CACHE_HOME="${XDG_CACHE_HOME:-$HOME/.cache}"
CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
WALLPAPER_IMAGE="$HOME/.local/share/backgrounds/flash-fallen-angelcore-wallpaper.svg"
CACHE_DIR="$CACHE_HOME/flash-kali-animated-wallpaper/angelcore-v1"
BASE_PNG="$CACHE_DIR/base.png"
VIDEO_FILE="$CACHE_DIR/animated.mp4"
LOWPAPER_PATH="$DATA_HOME/flash-kali-system-tuner/lowpaper"
LOWPAPER_CONFIG_DIR="$CONFIG_HOME/flash-kali-animated-wallpaper/lowpaper"

log() { printf '[FLASH][WALLPAPER][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][WALLPAPER][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH][WALLPAPER][ERROR] %s\n' "$*" >&2; exit 1; }

require_user() {
    [[ $EUID -ne 0 ]] || fail "Run as your normal desktop user, not with sudo."
    [[ -n "${HOME:-}" && "$HOME" != "/" ]] || fail "HOME is missing or unsafe."
    [[ "$(uname -s)" == "Linux" ]] || fail "This wallpaper controller is Linux-only."
}

prepare_directories() {
    for directory in "$CACHE_DIR" "$LOWPAPER_CONFIG_DIR"; do
        [[ ! -L "$directory" ]] || fail "Refusing a symbolic-link wallpaper directory: $directory"
        if [[ -e "$directory" && ! -d "$directory" ]]; then
            fail "Wallpaper path exists and is not a directory: $directory"
        fi
        install -d -m 0700 "$directory"
    done
}

generate_wallpaper() {
    [[ -f "$WALLPAPER_IMAGE" && ! -L "$WALLPAPER_IMAGE" ]] ||
        fail "The static OLED source wallpaper is missing: $WALLPAPER_IMAGE"
    command -v ffmpeg >/dev/null 2>&1 || fail "ffmpeg is required; run the FLASH Kali tuner installer again."
    command -v rsvg-convert >/dev/null 2>&1 || fail "librsvg2-bin is required; run the FLASH Kali tuner installer again."

    if [[ -s "$VIDEO_FILE" && "$VIDEO_FILE" -nt "$WALLPAPER_IMAGE" && "$VIDEO_FILE" -nt "${BASH_SOURCE[0]}" ]]; then
        return 0
    fi

    local base_tmp video_tmp
    base_tmp="$(mktemp "$CACHE_DIR/.base.XXXXXX.png")"
    video_tmp="$(mktemp "$CACHE_DIR/.animated.XXXXXX.mp4")"
    if ! rsvg-convert --width 960 --height 540 "$WALLPAPER_IMAGE" --output "$base_tmp"; then
        rm -f -- "$base_tmp" "$video_tmp"
        fail "Could not rasterize the OLED SVG wallpaper."
    fi

    # Eight-second monochrome motion cycle: slow silver shafts, floating-ash grid,
    # and a restrained luminance pulse. No neon colors or remote video are used.
    if ! ffmpeg -hide_banner -loglevel error -y \
        -loop 1 -framerate 12 -i "$base_tmp" \
        -vf "scale=960:540:flags=lanczos,drawgrid=width=160:height=90:thickness=1:color=0xC4CAD3@0.025,drawbox=x='mod(t*120,iw)':y=0:w=2:h=ih:color=0xE9EBF0@0.10:t=fill,drawbox=x=0:y='mod(t*67.5,ih)':w=iw:h=2:color=0xAEB4BF@0.07:t=fill,eq=brightness='0.008*sin(2*PI*t/8)':contrast=1.02,format=yuv420p" \
        -t 8 -r 12 -an -c:v libx264 -preset veryfast -crf 29 \
        -movflags +faststart "$video_tmp"; then
        rm -f -- "$base_tmp" "$video_tmp"
        fail "ffmpeg could not generate the animated Fallen Angelcore wallpaper."
    fi

    [[ -s "$video_tmp" ]] || {
        rm -f -- "$base_tmp" "$video_tmp"
        fail "The generated animated wallpaper is empty."
    }
    mv -f -- "$base_tmp" "$BASE_PNG"
    mv -f -- "$video_tmp" "$VIDEO_FILE"
    chmod 0600 "$BASE_PNG" "$VIDEO_FILE"
    log "Generated animated Fallen Angelcore wallpaper: 960x540, 12 FPS, 8-second loop."
}

backend_ready() {
    [[ -f "$LOWPAPER_PATH" && ! -L "$LOWPAPER_PATH" ]] ||
        fail "The pinned lowpaper renderer is not installed at $LOWPAPER_PATH."
    grep -Fq '# FLASH_LOWPPAPER_VENDOR_V1' "$LOWPAPER_PATH" ||
        fail "The lowpaper renderer identity check failed."
    command -v mpv >/dev/null 2>&1 || fail "mpv is required to play animated wallpapers."
}

is_xfce_session() {
    local desktop="${XDG_CURRENT_DESKTOP:-} ${XDG_SESSION_DESKTOP:-} ${DESKTOP_SESSION:-}"
    [[ "$desktop" == *XFCE* || "$desktop" == *xfce* ]] ||
        { command -v pgrep >/dev/null 2>&1 && { pgrep -x xfce4-panel >/dev/null 2>&1 || pgrep -x xfdesktop >/dev/null 2>&1; }; }
}

restore_xfce_desktop() {
    local shell_pid="" needs_restart=0
    if [[ -f "$LOWPAPER_PATH" && ! -L "$LOWPAPER_PATH" ]] &&
       grep -Fq '# FLASH_LOWPPAPER_VENDOR_V1' "$LOWPAPER_PATH"; then
        export FLASH_LOWPP_CONFIG_DIR="$LOWPAPER_CONFIG_DIR"
        "$LOWPAPER_PATH" stop >/dev/null 2>&1 || warn "Could not fully stop the old FLASH wallpaper layer."
    fi

    # Do not rewrite the user's Xfce wallpaper properties. lowpaper stop restores
    # only its own saved backdrop state; xfdesktop retains the selected image.
    if ! command -v xfdesktop >/dev/null 2>&1; then
        warn "xfdesktop is not installed; cannot restart the Xfce desktop shell."
        return 0
    fi

    shell_pid="$(pgrep -xo xfdesktop || true)"
    if [[ -z "$shell_pid" ]]; then
        needs_restart=1
    elif [[ -r "/proc/$shell_pid/environ" ]] &&
         tr '\0' '\n' < "/proc/$shell_pid/environ" 2>/dev/null | grep -q '^LD_PRELOAD='; then
        # The previous overlay injected the RGBA shim into xfdesktop's startup.
        needs_restart=1
    fi

    if (( needs_restart )); then
        xfdesktop --quit >/dev/null 2>&1 || true
        for _ in {1..30}; do
            pgrep -x xfdesktop >/dev/null 2>&1 || break
            sleep 0.1
        done
        # Launch without any inherited library injection.
        env -u LD_PRELOAD setsid xfdesktop </dev/null >/dev/null 2>&1 9>&- &
        log "Restarted xfdesktop without the previous transparency preload."
    else
        log "Native xfdesktop is already clean; left the running desktop shell untouched."
    fi
}

start_wallpaper() {
    [[ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]] ||
        fail "No graphical X11 or Wayland session was detected."
    if is_xfce_session; then
        restore_xfce_desktop
        log "Using the native Xfce static wallpaper; the Xfce animation overlay has been disabled by FLASH for desktop stability."
        return 0
    fi
    if [[ -n "${WAYLAND_DISPLAY:-}" && "${XDG_CURRENT_DESKTOP:-}" == *GNOME* ]]; then
        warn "GNOME Wayland does not expose the layer-shell surface this renderer needs; keeping the static wallpaper."
        return 0
    fi
    backend_ready
    prepare_directories
    generate_wallpaper
    export FLASH_LOWPP_CONFIG_DIR="$LOWPAPER_CONFIG_DIR"
    export PATH="$HOME/.local/bin:$PATH"
    if "$LOWPAPER_PATH" status 2>/dev/null | grep -q 'playing'; then
        log "Animated wallpaper is already active."
        return 0
    fi
    "$LOWPAPER_PATH" -f fill "$VIDEO_FILE"
    log "Animated wallpaper started. Playback pauses automatically under fullscreen/maximized applications."
}

stop_wallpaper() {
    if is_xfce_session; then
        restore_xfce_desktop
        log "Xfce desktop shell and native static wallpaper restored."
        return 0
    fi
    if [[ ! -f "$LOWPAPER_PATH" || -L "$LOWPAPER_PATH" ]]; then
        log "Animated wallpaper renderer is not installed; nothing to stop."
        return 0
    fi
    export FLASH_LOWPP_CONFIG_DIR="$LOWPAPER_CONFIG_DIR"
    "$LOWPAPER_PATH" stop || warn "The animated wallpaper renderer did not report a clean stop."
    log "Animated wallpaper stop requested; the previous desktop backdrop is restored by the renderer."
}

status_wallpaper() {
    printf 'FLASH Animated OLED Wallpaper %s\n' "$VERSION"
    printf 'Source SVG: %s\n' "$([[ -f "$WALLPAPER_IMAGE" ]] && echo present || echo missing)"
    printf 'Generated MP4: %s\n' "$([[ -s "$VIDEO_FILE" ]] && echo present || echo not-generated)"
    printf 'Renderer: %s\n' "$([[ -f "$LOWPAPER_PATH" && ! -L "$LOWPAPER_PATH" ]] && echo installed || echo missing)"
    if [[ -f "$LOWPAPER_PATH" && ! -L "$LOWPAPER_PATH" ]]; then
        export FLASH_LOWPP_CONFIG_DIR="$LOWPAPER_CONFIG_DIR"
        "$LOWPAPER_PATH" status || true
    fi
}

main() {
    local command="${1:-status}"
    shift || true
    [[ $# -eq 0 ]] || fail "Unexpected arguments. Use start, stop, repair, status, pause or resume."
    require_user
    case "$command" in
        start) start_wallpaper ;;
        stop) stop_wallpaper ;;
        repair) restore_xfce_desktop; log "Desktop recovery completed." ;;
        status) status_wallpaper ;;
        pause|resume|toggle)
            backend_ready
            export FLASH_LOWPP_CONFIG_DIR="$LOWPAPER_CONFIG_DIR"
            "$LOWPAPER_PATH" "$command"
            ;;
        *)
            fail "Unknown command '$command'. Use start, stop, status, pause, resume or toggle."
            ;;
    esac
}

main "$@"
