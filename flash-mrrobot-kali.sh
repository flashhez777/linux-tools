#!/usr/bin/env bash
# FLASH Mr. Robot Desktop setup for an existing Kali Linux installation.
# Installs MATE only when it is missing; never installs/reinstalls Kali Linux,
# removes another desktop environment, or runs a full system upgrade.

set -Eeuo pipefail

SCRIPT_NAME="FLASH Mr. Robot Desktop"
STATE_DIR="${HOME}/.local/share/flash-mrrobot-kali"
BACKUP_DIR="${STATE_DIR}/original-state"
WALLPAPER_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/assets/elliot-mr-robot-wallpaper.svg"
ICON_PAGE="https://www.mate-look.org/p/1012151"
DARK_THEME_URL="https://github.com/B00merang-Project/B00merang-Themes/releases/download/4.0/B00merang.Dark.v4.zip"

log()  { printf '[INFO] %s\n' "$*" >&2; }
warn() { printf '[WARN] %s\n' "$*" >&2; }
fail() { printf '[ERROR] %s\n' "$*" >&2; exit 1; }

# Retry APT when it reports lock contention. This handles both the dpkg
# frontend lock and the APT lists/cache locks, including races after a check.
# APT's native timeout handles ordinary contention; the outer retry covers
# versions/commands that still return immediately with a lock error.
APT_LOCK_TIMEOUT_SECONDS=900
APT_LOCK_RETRY_SECONDS=5
APT_NATIVE_LOCK_TIMEOUT_SECONDS=60

apt_get() {
  local log_file status started elapsed holder
  log_file="$(mktemp)"
  started=$SECONDS

  while :; do
    : > "$log_file"
    log "Running apt-get $* (native lock wait: ${APT_NATIVE_LOCK_TIMEOUT_SECONDS}s)..."

    if sudo env DEBIAN_FRONTEND=noninteractive apt-get \
        -o "DPkg::Lock::Timeout=${APT_NATIVE_LOCK_TIMEOUT_SECONDS}" "$@" \
        2>&1 | tee "$log_file"; then
      rm -f "$log_file"
      return 0
    else
      status=${PIPESTATUS[0]}
    fi

    if ! grep -Eqi 'Could not get lock|Unable to acquire .*lock|Waiting for cache lock' "$log_file"; then
      rm -f "$log_file"
      return "$status"
    fi

    elapsed=$((SECONDS - started))
    holder="$(sed -nE 's/.*held by process ([0-9]+).*/\1/p' "$log_file" | head -n1)"
    if [[ -n "$holder" ]] && kill -0 "$holder" 2>/dev/null; then
      log "APT lock is held by PID $holder:"
      ps -p "$holder" -o pid=,etime=,stat=,args= >&2 || true
    fi

    if (( elapsed >= APT_LOCK_TIMEOUT_SECONDS )); then
      rm -f "$log_file"
      fail "Timed out after ${APT_LOCK_TIMEOUT_SECONDS}s waiting for APT/dpkg. Let the other package operation finish, then rerun the installer. No lock files were removed and no processes were terminated."
    fi

    log "APT reported a lock conflict. Retrying in ${APT_LOCK_RETRY_SECONDS}s (elapsed ${elapsed}s/${APT_LOCK_TIMEOUT_SECONDS}s)..."
    sleep "$APT_LOCK_RETRY_SECONDS"
  done
}

usage() {
  cat <<'USAGE'
FLASH Mr. Robot Desktop — existing Kali Linux installation

Usage:
  ./flash-mrrobot-kali.sh [install] [--wallpaper /path/to/image]
  ./flash-mrrobot-kali.sh restore
  ./flash-mrrobot-kali.sh help

Install automatically:
  - Detects Kali Linux and the current desktop session.
  - Installs MATE only when mate-session is missing; it does NOT install Kali.
  - Installs Hack font, MATE themes/icons, and required download utilities.
  - Downloads and installs the B00merang Dark GTK theme.
  - Downloads and applies the bundled dark teal Elliot-style wallpaper; attempts the RaveH2O icon pack.
  - Applies Dust Blue window borders when available.
  - Sets MATE Terminal to Hack Regular 12, #AAAAAA text/palette, black
    background, and hidden scrollbar.
  - Creates Desktop/payloads and Desktop/wordlists without deleting contents.
  - Enables Caja's Computer desktop icon and selects MATE as x-session-manager.

Restore:
  Restores the user's saved MATE dconf settings and previous
  x-session-manager alternative. It does not uninstall packages or delete
  downloaded assets and desktop folders.

Run from a terminal inside your logged-in Kali desktop session as your normal
user. Do NOT run the script with sudo; it will request sudo when needed.
USAGE
}

require_command() {
  command -v "$1" >/dev/null 2>&1 || fail "Required command not found: $1"
}

is_kali() {
  [[ -f /etc/os-release ]] || return 1
  # shellcheck disable=SC1091
  . /etc/os-release
  [[ "${ID:-}" == "kali" || " ${ID_LIKE:-} " == *" kali "* ]]
}

is_image_file() {
  python3 - "$1" <<'PY'
import sys
import xml.etree.ElementTree as ET

try:
    with open(sys.argv[1], 'rb') as f:
        header = f.read(16)
except OSError:
    raise SystemExit(1)

raster = (
    header.startswith(b'\x89PNG\r\n\x1a\n')
    or header.startswith(b'\xff\xd8\xff')
    or (header.startswith(b'RIFF') and header[8:12] == b'WEBP')
    or header.startswith((b'GIF87a', b'GIF89a'))
)
svg = False
try:
    root = ET.parse(sys.argv[1]).getroot()
    svg = root.tag.split('}')[-1].lower() == 'svg'
except (OSError, ET.ParseError):
    pass

raise SystemExit(0 if raster or svg else 1)
PY
}

capture_baseline() {
  mkdir -p "$STATE_DIR"
  if [[ -f "${BACKUP_DIR}/.baseline-captured" ]]; then
    log "Original restore point already exists; preserving it."
    return
  fi

  mkdir -p "$BACKUP_DIR"
  dconf dump /org/mate/ > "${BACKUP_DIR}/mate.dconf" 2>/dev/null || : > "${BACKUP_DIR}/mate.dconf"
  update-alternatives --query x-session-manager 2>/dev/null \
    | sed -n 's/^Value: //p' > "${BACKUP_DIR}/x-session-manager.value" || : > "${BACKUP_DIR}/x-session-manager.value"
  date --iso-8601=seconds > "${BACKUP_DIR}/captured-at.txt" 2>/dev/null || date > "${BACKUP_DIR}/captured-at.txt"
  touch "${BACKUP_DIR}/.baseline-captured"
  log "Saved original MATE settings and session-manager selection."
}

fetch_wallpaper_from_repo() {
  local dest_dir dest_file
  dest_dir="${HOME}/Pictures/Wallpapers"
  dest_file="${dest_dir}/elliot-mr-robot-wallpaper.svg"
  mkdir -p "$dest_dir"

  log "Downloading the bundled FLASH Mr. Robot-inspired wallpaper..."
  if ! curl --fail --location --silent --show-error --retry 3 \
      --connect-timeout 10 --max-time 60 \
      "$WALLPAPER_URL" -o "${dest_file}.part"; then
    rm -f "${dest_file}.part"
    if is_image_file "$dest_file"; then
      log "Using the previously downloaded wallpaper."
      printf '%s\n' "$dest_file"
      return 0
    fi
    warn "The bundled wallpaper could not be downloaded."
    return 1
  fi

  if ! is_image_file "${dest_file}.part"; then
    rm -f "${dest_file}.part"
    warn "The wallpaper endpoint returned an invalid image."
    return 1
  fi

  mv -f "${dest_file}.part" "$dest_file"
  log "Installed the bundled wallpaper at $dest_file."
  printf '%s\n' "$dest_file"
}

install_dark_theme() {
  local tmp archive theme_root
  tmp="$(mktemp -d)"
  archive="${tmp}/b00merang-dark.zip"
  log "Downloading B00merang Dark GTK theme..."
  if ! curl --fail --location --silent --show-error --retry 2 --max-time 90 \
      "$DARK_THEME_URL" -o "$archive"; then
    rm -rf "$tmp"
    warn "B00merang Dark download failed; the current desktop theme will be left unchanged if no fallback exists."
    return 1
  fi
  if ! unzip -tq "$archive" >/dev/null 2>&1; then
    rm -rf "$tmp"
    warn "B00merang Dark archive failed validation."
    return 1
  fi
  mkdir -p "${HOME}/.themes"
  if ! unzip -qq "$archive" -d "${tmp}/unpacked"; then
    rm -rf "$tmp"
    warn "Could not extract B00merang Dark."
    return 1
  fi
  theme_root="$(find "${tmp}/unpacked" -type f -name index.theme -printf '%h\n' 2>/dev/null | while IFS= read -r d; do
      if [[ -d "$d/gtk-2.0" || -d "$d/gtk-3.0" ]]; then printf '%s\n' "$d"; break; fi
    done)"
  if [[ -z "$theme_root" ]]; then
    rm -rf "$tmp"
    warn "B00merang archive did not contain a recognizable GTK theme directory."
    return 1
  fi
  if [[ -f "${HOME}/.themes/B00merang Dark/index.theme" ]]; then
    rm -rf "$tmp"
    log "B00merang Dark already exists; preserving the existing theme directory."
    return 0
  fi
  mkdir -p "${HOME}/.themes/B00merang Dark"
  cp -a "$theme_root/." "${HOME}/.themes/B00merang Dark/"
  rm -rf "$tmp"
  log "Installed B00merang Dark in ~/.themes/B00merang Dark."
}

install_ocs_icon_pack() {
  # The original Pling/MATE-Look page is dynamic. Try archive links exposed in
  # its HTML; if it no longer exposes a direct archive, leave the current
  # desktop icon theme unchanged instead of guessing at a third-party file URL.
  local page_file links_file url tmp archive installed=1
  page_file="$(mktemp)"
  links_file="$(mktemp)"
  tmp="$(mktemp -d)"
  for page in "$ICON_PAGE" "https://www.pling.com/p/1012151"; do
    if curl --fail --location --silent --show-error --max-time 25 \
        --user-agent 'Mozilla/5.0' "$page" -o "$page_file"; then
      break
    fi
  done

  if [[ -s "$page_file" ]]; then
    python3 - "$page_file" > "$links_file" <<'PY'
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse
import sys
base='https://www.mate-look.org/p/1012151'
allowed=('mate-look.org','opendesktop.org','pling.com')
class P(HTMLParser):
    def __init__(self): super().__init__(); self.links=[]
    def handle_starttag(self, tag, attrs):
        if tag.lower()!='a': return
        a=dict(attrs); href=a.get('href','').strip()
        text=(a.get('aria-label','')+' '+a.get('title','')).lower()
        if not href: return
        full=urljoin(base,href); p=urlparse(full)
        path=p.path.lower()
        if any(x in path for x in ('download','file')) or path.endswith(('.zip','.tar.gz','.tgz','.tar.xz')) or 'download' in text:
            if p.scheme=='https' and any(p.hostname==d or (p.hostname or '').endswith('.'+d) for d in allowed):
                self.links.append(full)
p=P()
try:
    with open(sys.argv[1], encoding='utf-8', errors='replace') as f: p.feed(f.read())
except OSError: pass
for u in dict.fromkeys(p.links): print(u)
PY
  fi

  while IFS= read -r url; do
    [[ -n "$url" ]] || continue
    archive="${tmp}/icon-pack"
    if ! curl --fail --location --silent --show-error --max-time 60 "$url" -o "$archive"; then
      rm -f "$archive"
      continue
    fi
    mkdir -p "${tmp}/unpacked"
    if unzip -tq "$archive" >/dev/null 2>&1; then
      unzip -qq "$archive" -d "${tmp}/unpacked" || { rm -f "$archive"; continue; }
    elif tar -tf "$archive" >/dev/null 2>&1; then
      tar --extract --file "$archive" --directory "${tmp}/unpacked" \
        --no-same-owner --no-same-permissions || { rm -f "$archive"; continue; }
    else
      rm -f "$archive"
      continue
    fi
    local root
    root="$(find "${tmp}/unpacked" -type f -name index.theme -printf '%h\n' 2>/dev/null | head -n1)"
    if [[ -n "$root" ]]; then
      mkdir -p "${HOME}/.icons"
      local name
      name="$(basename "$root")"
      [[ "$name" != "." ]] || name="RaveH2O"
      if [[ -e "${HOME}/.icons/${name}" ]]; then
        warn "Icon directory ~/.icons/${name} already exists; preserving it."
        break
      fi
      cp -a "$root" "${HOME}/.icons/${name}"
      log "Installed the icon archive exposed by the original icon-pack page."
      installed=0
      break
    fi
    rm -f "$archive"
  done < "$links_file"

  rm -rf "$tmp"
  rm -f "$page_file" "$links_file"
  if (( installed != 0 )); then
    warn "The old RaveH2O page did not expose a usable direct archive. The current desktop icon theme will be left unchanged."
    return 1
  fi
  return 0
}

set_gsetting() {
  local schema="$1" key="$2" value="$3"
  if gsettings list-schemas | grep -Fxq "$schema" && \
     gsettings list-keys "$schema" 2>/dev/null | grep -Fxq "$key"; then
    if gsettings set "$schema" "$key" "$value" 2>/dev/null; then
      log "Set ${schema}.${key}"
    else
      warn "Could not set ${schema}.${key}; leaving it unchanged."
    fi
  else
    warn "Setting not available: ${schema}.${key}"
  fi
}

apply_terminal_profile() {
  local profile_id profile_schema palette pair key value
  if ! gsettings list-schemas | grep -Fxq 'org.mate.Terminal.ProfilesList'; then
    warn "MATE Terminal schema unavailable; terminal styling was skipped."
    return
  fi
  profile_id="$(gsettings get org.mate.Terminal.ProfilesList default-profile 2>/dev/null | tr -d "'" || true)"
  [[ -n "$profile_id" && "$profile_id" != "@as" ]] || profile_id="default"
  profile_schema="org.mate.terminal.profile:/org/mate/terminal/profiles/${profile_id}/"
  if ! gsettings list-keys "$profile_schema" >/dev/null 2>&1; then
    profile_id="default"
    profile_schema="org.mate.terminal.profile:/org/mate/terminal/profiles/default/"
  fi
  if ! gsettings list-keys "$profile_schema" >/dev/null 2>&1; then
    warn "Could not locate the default MATE Terminal profile."
    return
  fi

  palette="['#AAAAAA', '#AAAAAA', '#AAAAAA', '#AAAAAA', '#AAAAAA', '#AAAAAA', '#AAAAAA', '#AAAAAA', '#AAAAAA', '#AAAAAA', '#AAAAAA', '#AAAAAA', '#AAAAAA', '#AAAAAA', '#AAAAAA', '#AAAAAA']"
  while IFS='|' read -r key value; do
    [[ -n "$key" ]] || continue
    if gsettings list-keys "$profile_schema" 2>/dev/null | grep -Fxq "$key"; then
      gsettings set "$profile_schema" "$key" "$value" 2>/dev/null || warn "Could not set MATE Terminal key: $key"
    fi
  done <<'VALUES'
font|'Hack 12'
use-system-font|false
use-theme-colors|false
foreground-color|'#AAAAAA'
background-color|'#000000'
bold-color|'#AAAAAA'
bold-color-same-as-fg|true
scrollbar-position|hidden
VALUES

  if gsettings list-keys "$profile_schema" 2>/dev/null | grep -Fxq palette; then
    gsettings set "$profile_schema" palette "$palette" 2>/dev/null || warn "Could not set terminal palette."
  fi
  log "Configured MATE Terminal: Hack 12, #AAAAAA palette/text, black background, no scrollbar."
}


backup_xfce_file() {
  local source="$1" name="$2" backup_root
  backup_root="${BACKUP_DIR}/xfce"
  mkdir -p "$backup_root"
  if [[ -f "$source" ]]; then
    cp -a -- "$source" "${backup_root}/${name}"
  else
    : > "${backup_root}/${name}.missing"
  fi
}

capture_xfce_baseline() {
  local config="${HOME}/.config/xfce4"
  if [[ -f "${BACKUP_DIR}/.xfce-baseline-captured" ]]; then
    log "Original Xfce restore point already exists; preserving it."
    return
  fi
  backup_xfce_file "${config}/xfconf/xfce-perchannel-xml/xsettings.xml" "xsettings.xml"
  backup_xfce_file "${config}/xfconf/xfce-perchannel-xml/xfwm4.xml" "xfwm4.xml"
  backup_xfce_file "${config}/xfconf/xfce-perchannel-xml/xfce4-desktop.xml" "xfce4-desktop.xml"
  backup_xfce_file "${config}/terminal/terminalrc" "terminalrc"
  date --iso-8601=seconds > "${BACKUP_DIR}/xfce-captured-at.txt" 2>/dev/null || date > "${BACKUP_DIR}/xfce-captured-at.txt"
  touch "${BACKUP_DIR}/.xfce-baseline-captured"
  log "Saved original Xfce appearance and terminal configuration."
}

detect_undercover_mode() {
  local gtk_theme icon_theme wm_theme values
  gtk_theme="$(xfconf-query -c xsettings -p /Net/ThemeName 2>/dev/null || true)"
  icon_theme="$(xfconf-query -c xsettings -p /Net/IconThemeName 2>/dev/null || true)"
  wm_theme="$(xfconf-query -c xfwm4 -p /general/theme 2>/dev/null || true)"
  values="$(printf '%s\n' "$gtk_theme" "$icon_theme" "$wm_theme" | tr '[:upper:]' '[:lower:]')"
  # Do not call kali-undercover: it is a toggle, not a status query.
  [[ "$values" == *windows-10* || "$values" == *windows10* || "$values" == *undercover* ]]
}

apply_xfce_terminal_profile() {
  local terminal_config="${HOME}/.config/xfce4/terminal/terminalrc"
  mkdir -p "$(dirname "$terminal_config")"

  python3 - "$terminal_config" <<'PY'
from pathlib import Path
import sys

path = Path(sys.argv[1])
text = path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""
updates = {
    "FontName": "Hack Regular 12",
    "ColorForeground": "#AAAAAA",
    "ColorBackground": "#000000",
    "ColorBold": "#AAAAAA",
    "ColorBoldUseDefault": "FALSE",
    "ColorUseTheme": "FALSE",
    "ColorPalette": ";".join(["#AAAAAA"] * 16),
    "ScrollingBar": "TERMINAL_SCROLLBAR_NONE",
}
lines = text.splitlines()
out = []
in_config = False
found_config = False
written = set()

def append_missing():
    for key, value in updates.items():
        if key not in written:
            out.append(f"{key}={value}")
            written.add(key)

for line in lines:
    stripped = line.strip()
    if stripped.startswith("[") and stripped.endswith("]"):
        if in_config:
            append_missing()
        in_config = stripped == "[Configuration]"
        found_config = found_config or in_config
        out.append(line)
        continue
    if in_config and "=" in line:
        key = line.split("=", 1)[0].strip()
        if key in updates:
            if key not in written:
                out.append(f"{key}={updates[key]}")
                written.add(key)
            continue
    out.append(line)

if in_config:
    append_missing()
elif not found_config:
    if out and out[-1] != "":
        out.append("")
    out.append("[Configuration]")
    append_missing()

path.write_text("\n".join(out) + "\n", encoding="utf-8")
PY

  log "Configured XFCE Terminal: Hack 12, #AAAAAA palette/text, black background, no scrollbar."
}

set_xfconf_value() {
  local channel="$1" property="$2" value="$3"
  if xfconf-query -c "$channel" -p "$property" >/dev/null 2>&1; then
    xfconf-query -c "$channel" -p "$property" --set "$value" >/dev/null 2>&1 \
      || warn "Could not set Xfce property ${channel}.${property}."
  else
    warn "Xfce property is unavailable; left unchanged: ${channel}.${property}"
  fi
}

apply_xfce_appearance() {
  local gtk_theme="" icon_theme="" window_theme="" property candidate
  local -a wallpaper_properties=()

  if [[ "${UNDERCOVER_ACTIVE:-0}" == "1" ]]; then
    log "Kali Undercover Windows 10 appearance detected."
    log "Preserving Undercover GTK theme, Windows icons, window borders, panels, and desktop icons."
    log "Applying the requested FLASH wallpaper without changing the rest of the Undercover profile."
  else
    if [[ -d "${HOME}/.themes/B00merang Dark" ]]; then
      gtk_theme="B00merang Dark"
    elif [[ -d /usr/share/themes/BlackMATE ]]; then
      gtk_theme="BlackMATE"
    fi
    if [[ -n "$gtk_theme" ]]; then
      set_xfconf_value xsettings /Net/ThemeName "$gtk_theme"
    fi

    for candidate in RaveH2O raveh2o; do
      if [[ -f "${HOME}/.icons/${candidate}/index.theme" || -f "/usr/share/icons/${candidate}/index.theme" ]]; then
        icon_theme="$candidate"
        break
      fi
    done
    if [[ -n "$icon_theme" ]]; then
      set_xfconf_value xsettings /Net/IconThemeName "$icon_theme"
    fi

    for candidate in DustBlue Dust-Blue; do
      if [[ -d "/usr/share/themes/${candidate}/xfwm4" || -d "${HOME}/.themes/${candidate}/xfwm4" ]]; then
        window_theme="$candidate"
        break
      fi
    done
    if [[ -n "$window_theme" ]]; then
      set_xfconf_value xfwm4 /general/theme "$window_theme"
    fi

    if xfconf-query -c xfce4-desktop -p /desktop-icons/file-icons/show-filesystem >/dev/null 2>&1; then
      set_xfconf_value xfce4-desktop /desktop-icons/file-icons/show-filesystem true
    fi
  fi

  # Wallpaper is applied in both normal XFCE and Kali Undercover modes.
  if [[ -n "${WALLPAPER_PATH:-}" && -f "${WALLPAPER_PATH}" ]]; then
    while IFS= read -r property; do
      [[ "$property" == */last-image ]] && wallpaper_properties+=("$property")
    done < <(xfconf-query -c xfce4-desktop -l 2>/dev/null || true)
    for property in "${wallpaper_properties[@]}"; do
      set_xfconf_value xfce4-desktop "$property" "$WALLPAPER_PATH"
    done
    if [[ "${#wallpaper_properties[@]}" -gt 0 ]]; then
      log "Applied the FLASH Mr. Robot-inspired wallpaper to Xfce workspaces."
    else
      warn "No existing Xfce wallpaper property was found; desktop background was left unchanged."
    fi
  fi
}

install_xfce_mode() {
  local desktop_dir wallpaper_path
  is_kali || fail "This installer is for an existing Kali Linux system."
  local -a packages

  [[ "$EUID" -ne 0 ]] || fail "Run as your normal desktop user, without sudo."
  require_command sudo
  require_command apt-get
  require_command python3
  require_command curl
  require_command xdg-user-dir
  require_command pgrep

  [[ -n "${DBUS_SESSION_BUS_ADDRESS:-}" ]] \
    || fail "No graphical D-Bus session found. Run this from a terminal inside your logged-in Xfce session."

  log "Detected an active Xfce session. Kali Undercover compatibility mode selected."
  log "MATE will not be installed and the current login session will not be changed."
  sudo -v
  log "Refreshing APT package indexes..."
  apt_get update

  packages=(fonts-hack xfce4-terminal xfconf librsvg2-common curl ca-certificates python3 unzip xdg-user-dirs)
  if ! command -v kali-undercover >/dev/null 2>&1; then
    packages+=(kali-undercover)
  fi

  log "Installing missing Xfce/Undercover requirements..."
  apt_get install -y "${packages[@]}"
  require_command xfconf-query
  require_command xfce4-terminal

  capture_xfce_baseline
  if detect_undercover_mode; then
    UNDERCOVER_ACTIVE=1
    log "Windows 10 Undercover theme detected."
  else
    UNDERCOVER_ACTIVE=0
    log "Undercover theme is not currently active; regular Mr. Robot Xfce styling may be applied."
  fi

  install_dark_theme || true
  install_ocs_icon_pack || true

  wallpaper_path=""
  if [[ -n "${WALLPAPER_INPUT:-}" ]]; then
    [[ -f "$WALLPAPER_INPUT" ]] || fail "Wallpaper file does not exist: $WALLPAPER_INPUT"
    is_image_file "$WALLPAPER_INPUT" || fail "Wallpaper file is not a supported image: $WALLPAPER_INPUT"
    mkdir -p "${HOME}/Pictures/Wallpapers"
    wallpaper_path="${HOME}/Pictures/Wallpapers/elliot-mr-robot.${WALLPAPER_INPUT##*.}"
    cp -f -- "$WALLPAPER_INPUT" "$wallpaper_path"
  else
    wallpaper_path="$(fetch_wallpaper_from_repo || true)"
  fi
  WALLPAPER_PATH="$wallpaper_path"

  apply_xfce_terminal_profile
  apply_xfce_appearance

  desktop_dir="$(xdg-user-dir DESKTOP 2>/dev/null || true)"
  [[ -n "$desktop_dir" ]] || desktop_dir="${HOME}/Desktop"
  mkdir -p "${desktop_dir}/payloads" "${desktop_dir}/wordlists"
  log "Created Desktop/payloads and Desktop/wordlists."
  log "Current Xfce session and default login manager were left unchanged."

  printf '\n%s\n' "============================================================" \
    " ${SCRIPT_NAME} installation complete" \
    "============================================================" \
    "Desktop mode configured: Xfce" \
    "Kali Linux was not reinstalled; no desktop was removed." \
    "Original Xfce settings backup: ${BACKUP_DIR}/xfce" \
    "Restore command: $0 restore"
  if [[ "$UNDERCOVER_ACTIVE" == "1" ]]; then
    printf '%s\n' "Kali Undercover Windows 10 appearance was preserved."
  fi
}

install_mode() {
  local wallpaper_path desktop_dir gtk_theme icon_theme window_theme current_de
  local -a packages

  local session_text
  session_text="$(printf '%s %s' "${XDG_CURRENT_DESKTOP:-}" "${DESKTOP_SESSION:-}" | tr '[:upper:]' '[:lower:]')"
  if [[ "$session_text" == *xfce* ]] || { command -v xfce4-session >/dev/null 2>&1 && pgrep -u "$UID" -x xfce4-session >/dev/null 2>&1; }; then
    install_xfce_mode
    return
  fi
  [[ "$EUID" -ne 0 ]] || fail "Run as your normal desktop user, without sudo."
  is_kali || fail "This installer is for an existing Kali Linux system."
  require_command sudo
  require_command apt-get
  require_command grep
  require_command python3
  require_command curl
  require_command gsettings
  require_command xdg-user-dir
  require_command update-alternatives
  require_command dpkg-query

  if [[ -z "${DBUS_SESSION_BUS_ADDRESS:-}" ]]; then
    fail "No graphical D-Bus session found. Open a terminal inside your logged-in Kali desktop and run this script there."
  fi

  current_de="${XDG_CURRENT_DESKTOP:-unknown}"
  log "Detected Kali Linux; current desktop session: ${current_de}."
  log "This script will not reinstall Kali or remove/replace your existing desktop."
  sudo -v

  log "Refreshing APT package indexes..."
  apt_get update

  packages=(dconf-cli mate-terminal mate-themes mate-icon-theme fonts-hack librsvg2-common \
            curl ca-certificates python3 unzip)
  if ! command -v mate-session >/dev/null 2>&1; then
    log "MATE is not installed; adding Kali's MATE desktop package."
    packages+=(kali-desktop-mate)
  else
    log "MATE is already installed; skipping the desktop metapackage."
  fi

  log "Installing missing requirements from Kali repositories..."
  apt_get install -y "${packages[@]}"

  capture_baseline

  # Install custom themes/assets to the current user's home directory.
  install_dark_theme || true
  install_ocs_icon_pack || true

  wallpaper_path=""
  if [[ -n "${WALLPAPER_INPUT:-}" ]]; then
    [[ -f "$WALLPAPER_INPUT" ]] || fail "Wallpaper file does not exist: $WALLPAPER_INPUT"
    is_image_file "$WALLPAPER_INPUT" || fail "Wallpaper file is not a supported image: $WALLPAPER_INPUT"
    mkdir -p "${HOME}/Pictures/Wallpapers"
    wallpaper_path="${HOME}/Pictures/Wallpapers/elliot-mr-robot.${WALLPAPER_INPUT##*.}"
    cp -f -- "$WALLPAPER_INPUT" "$wallpaper_path"
  else
    wallpaper_path="$(fetch_wallpaper_from_repo || true)"
  fi

  # Select the actual guide theme; use BlackMATE only if the download is unavailable.
  gtk_theme=""
  if [[ -d "${HOME}/.themes/B00merang Dark" ]]; then
    gtk_theme="B00merang Dark"
  elif [[ -d /usr/share/themes/BlackMATE ]]; then
    gtk_theme="BlackMATE"
  elif [[ -d /usr/share/themes/BlackMate ]]; then
    gtk_theme="BlackMate"
  fi
  if [[ -n "$gtk_theme" ]]; then
    set_gsetting org.mate.interface gtk-theme "'$gtk_theme'"
  else
    warn "Neither B00merang Dark nor BlackMATE is available; GTK theme unchanged."
  fi

  # Prefer RaveH2O when the icon archive installed successfully, otherwise MATE.
  icon_theme=""
  for candidate in "RaveH2O" "raveh2o" "mate" "MATE"; do
    if [[ -f "${HOME}/.icons/${candidate}/index.theme" || -f "/usr/share/icons/${candidate}/index.theme" ]]; then
      icon_theme="$candidate"
      break
    fi
  done
  if [[ -n "$icon_theme" ]]; then
    set_gsetting org.mate.interface icon-theme "'$icon_theme'"
  else
    warn "No usable MATE icon theme was found; icon theme unchanged."
  fi

  window_theme=""
  for candidate in DustBlue Dust-Blue; do
    if [[ -d "/usr/share/themes/${candidate}/metacity-1" || -d "${HOME}/.themes/${candidate}/metacity-1" ]]; then
      window_theme="$candidate"
      break
    fi
  done
  if [[ -n "$window_theme" ]]; then
    set_gsetting org.mate.Marco.general theme "'$window_theme'"
  else
    warn "Dust Blue was not present in the installed MATE theme files; Marco window theme left unchanged."
  fi

  set_gsetting org.mate.background color-shading-type "'solid'"
  set_gsetting org.mate.background primary-color "'#000000'"
  if [[ -n "$wallpaper_path" && -f "$wallpaper_path" ]]; then
    set_gsetting org.mate.background picture-options "'zoom'"
    set_gsetting org.mate.background picture-filename "'$wallpaper_path'"
    log "Applied Elliot wallpaper: $wallpaper_path"
  else
    set_gsetting org.mate.background picture-filename "''"
    warn "Wallpaper unavailable from the legacy source; applied a solid black background."
  fi

  apply_terminal_profile

  desktop_dir="$(xdg-user-dir DESKTOP 2>/dev/null || true)"
  [[ -n "$desktop_dir" ]] || desktop_dir="${HOME}/Desktop"
  mkdir -p "${desktop_dir}/payloads" "${desktop_dir}/wordlists"
  log "Created Desktop/payloads and Desktop/wordlists."
  set_gsetting org.mate.caja.desktop computer-icon-visible true

  if update-alternatives --list x-session-manager 2>/dev/null | grep -Fxq '/usr/bin/mate-session'; then
    sudo update-alternatives --set x-session-manager /usr/bin/mate-session
    log "Selected MATE as x-session-manager. Your previous desktop remains installed."
  else
    warn "MATE session alternative was not found; choose MATE in the login session menu."
  fi

  printf '\n%s\n' "============================================================" \
    " ${SCRIPT_NAME} installation complete" \
    "============================================================" \
    "Kali Linux itself was not reinstalled." \
    "Existing desktop environments were not removed." \
    "Log out and choose the MATE session to use the configured desktop." \
    "Original settings backup: ${BACKUP_DIR}" \
    "Restore command: $0 restore"
  [[ -n "$wallpaper_path" ]] || printf '%s\n' "Wallpaper: unavailable; black background applied."
}

restore_saved_file() {
  local backup_file="$1" target="$2"
  if [[ -f "${backup_file}.missing" ]]; then
    rm -f -- "$target"
  elif [[ -f "$backup_file" ]]; then
    mkdir -p "$(dirname "$target")"
    cp -a -- "$backup_file" "$target"
  fi
}

restore_mode() {
  [[ "$EUID" -ne 0 ]] || fail "Run as your normal desktop user, without sudo."
  [[ -f "${BACKUP_DIR}/.baseline-captured" || -f "${BACKUP_DIR}/.xfce-baseline-captured" ]] \
    || fail "No saved baseline was found at ${BACKUP_DIR}."
  if [[ -f "${BACKUP_DIR}/.xfce-baseline-captured" ]]; then
    local xfce_config="${HOME}/.config/xfce4"
    restore_saved_file "${BACKUP_DIR}/xfce/xsettings.xml" "${xfce_config}/xfconf/xfce-perchannel-xml/xsettings.xml"
    restore_saved_file "${BACKUP_DIR}/xfce/xfwm4.xml" "${xfce_config}/xfconf/xfce-perchannel-xml/xfwm4.xml"
    restore_saved_file "${BACKUP_DIR}/xfce/xfce4-desktop.xml" "${xfce_config}/xfconf/xfce-perchannel-xml/xfce4-desktop.xml"
    restore_saved_file "${BACKUP_DIR}/xfce/terminalrc" "${xfce_config}/terminal/terminalrc"
    log "Restored saved Xfce appearance and XFCE Terminal configuration."
    warn "Log out and back into Xfce to reload every restored channel setting."
  fi
  if [[ -f "${BACKUP_DIR}/.baseline-captured" ]]; then
    require_command dconf
    require_command update-alternatives

    if [[ -s "${BACKUP_DIR}/mate.dconf" ]]; then
    dconf load /org/mate/ < "${BACKUP_DIR}/mate.dconf" || warn "Could not restore all MATE settings."
  fi
  if [[ -s "${BACKUP_DIR}/x-session-manager.value" ]]; then
    local previous
    previous="$(cat "${BACKUP_DIR}/x-session-manager.value")"
    if [[ -n "$previous" ]] && update-alternatives --list x-session-manager 2>/dev/null | grep -Fxq "$previous"; then
      sudo update-alternatives --set x-session-manager "$previous"
      log "Restored x-session-manager to $previous."
    else
      warn "Previous session manager is unavailable; alternative was not changed."
    fi
  fi
  fi
  log "Restore completed. Installed packages, downloaded assets, and desktop folders were left in place."
}

ACTION="install"
if [[ $# -gt 0 && "$1" != --* ]]; then
  ACTION="$1"
  shift
fi
WALLPAPER_INPUT=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --wallpaper)
      [[ $# -ge 2 ]] || fail "--wallpaper requires a file path."
      WALLPAPER_INPUT="$2"
      shift 2
      ;;
    -h|--help|help)
      usage
      exit 0
      ;;
    *) fail "Unknown argument: $1" ;;
  esac
done

case "$ACTION" in
  install) install_mode ;;
  restore) restore_mode ;;
  help|-h|--help) usage ;;
  *) fail "Unknown action: $ACTION. Use install, restore, or help." ;;
esac