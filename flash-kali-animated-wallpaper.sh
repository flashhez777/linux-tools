#!/usr/bin/env bash
# FLASH_KALI_ANIMATED_WALLPAPER_V1
# Original FLASH motion layer generated from the user's installed OLED SVG.
set -Eeuo pipefail

VERSION="1.0.0"
INSTALL_ID="FLASH_KALI_ANIMATED_WALLPAPER_V1"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
CACHE_HOME="${XDG_CACHE_HOME:-$HOME/.cache}"
CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
WALLPAPER_IMAGE="$HOME/.local/share/backgrounds/flash-elliot-mr-robot-oled-wallpaper.svg"
CACHE_DIR="$CACHE_HOME/flash-kali-animated-wallpaper"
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

    # Eight-second seamless motion cycle: moving scan beams and a subtle HUD grid.
    # This is generated locally from FLASH's static OLED art; no remote video is fetched.
    if ! ffmpeg -hide_banner -loglevel error -y \
        -loop 1 -framerate 12 -i "$base_tmp" \
        -vf "scale=960:540:flags=lanczos,drawgrid=width=160:height=90:thickness=1:color=0x00E5C0@0.035,drawbox=x='mod(t*120,iw)':y=0:w=2:h=ih:color=0x00E5C0@0.16:t=fill,drawbox=x=0:y='mod(t*67.5,ih)':w=iw:h=2:color=0x60A5FA@0.15:t=fill,eq=brightness='0.012*sin(2*PI*t/8)':contrast=1.025,format=yuv420p" \
        -t 8 -r 12 -an -c:v libx264 -preset veryfast -crf 29 \
        -movflags +faststart "$video_tmp"; then
        rm -f -- "$base_tmp" "$video_tmp"
        fail "ffmpeg could not generate the animated OLED wallpaper."
    fi

    [[ -s "$video_tmp" ]] || {
        rm -f -- "$base_tmp" "$video_tmp"
        fail "The generated animated wallpaper is empty."
    }
    mv -f -- "$base_tmp" "$BASE_PNG"
    mv -f -- "$video_tmp" "$VIDEO_FILE"
    chmod 0600 "$BASE_PNG" "$VIDEO_FILE"
    log "Generated animated OLED wallpaper: 960x540, 12 FPS, 8-second loop."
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
    [[ "$desktop" == *XFCE* || "$desktop" == *xfce* ]]
}

restore_xfce_desktop() {
    local was_running=0 status_output="" property style_property
    if [[ -f "$LOWPAPER_PATH" && ! -L "$LOWPAPER_PATH" ]] &&
       grep -Fq '# FLASH_LOWPPAPER_VENDOR_V1' "$LOWPAPER_PATH"; then
        export FLASH_LOWPP_CONFIG_DIR="$LOWPAPER_CONFIG_DIR"
        status_output="$("$LOWPAPER_PATH" status 2>/dev/null || true)"
        [[ "$status_output" == *playing* || "$status_output" == *paused* ]] && was_running=1
        "$LOWPAPER_PATH" stop >/dev/null 2>&1 || warn "Could not fully stop the old FLASH wallpaper layer."
    fi

    # Restore a native Xfce-managed static backdrop; never rely on the video overlay.
    if command -v xfconf-query >/dev/null 2>&1 && [[ -s "$WALLPAPER_IMAGE" ]]; then
        while IFS= read -r property; do
            case "$property" in
                */last-image)
                    xfconf-query -c xfce4-desktop -p "$property" --set "$WALLPAPER_IMAGE" >/dev/null 2>&1 || true
                    style_property="${property%last-image}image-style"
                    xfconf-query -c xfce4-desktop -p "$style_property" --set 5 >/dev/null 2>&1 || true
                    ;;
            esac
        done < <(xfconf-query -c xfce4-desktop -l 2>/dev/null || true)
    fi

    # Drop an inherited LD_PRELOAD before starting the desktop shell again.
    if (( was_running )) || ! pgrep -x xfdesktop >/dev/null 2>&1; then
        if command -v xfdesktop >/dev/null 2>&1; then
            xfdesktop --quit >/dev/null 2>&1 || true
            for _ in {1..30}; do
                pgrep -x xfdesktop >/dev/null 2>&1 || break
                sleep 0.1
            done
            env -u LD_PRELOAD setsid xfdesktop </dev/null >/dev/null 2>&1 9>&- &
        else
            warn "xfdesktop is not installed; cannot restart the Xfce desktop shell."
        fi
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
