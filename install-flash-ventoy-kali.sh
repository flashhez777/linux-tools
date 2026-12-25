#!/usr/bin/env bash
# FLASH Ventoy installer for Kali / Debian-family desktops.
# Downloads and verifies the upstream release, installs the Linux tools under
# /opt/flash-ventoy, and creates a desktop + application-menu launcher.
# It NEVER installs Ventoy to a USB device.
set -Eeuo pipefail

readonly UPSTREAM_API='https://api.github.com/repos/ventoy/Ventoy/releases/latest'
readonly INSTALL_ROOT='/opt/flash-ventoy'
readonly RELEASES_DIR="${INSTALL_ROOT}/releases"
readonly CURRENT_LINK="${INSTALL_ROOT}/current"
readonly LAUNCHER_NAME='flash-ventoy-gui'
readonly LAUNCHER_MARKER='# FLASH_VENTOY_MANAGED_LAUNCHER'

TMP_DIR=''
STAGE_DIR=''

log()  { printf '[FLASH][VENTOY][INFO] %s\n' "$*" >&2; }
warn() { printf '[FLASH][VENTOY][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH][VENTOY][ERROR] %s\n' "$*" >&2; exit 1; }

cleanup() {
  [[ -z "$TMP_DIR" ]] || rm -rf -- "$TMP_DIR"
  if [[ -n "$STAGE_DIR" ]] && command -v sudo >/dev/null 2>&1; then
    sudo rm -rf -- "$STAGE_DIR" >/dev/null 2>&1 || true
  fi
}
trap cleanup EXIT

usage() {
  cat <<'USAGE'
FLASH Ventoy installer — Kali Linux / Debian-family desktops

Usage:
  install-flash-ventoy-kali.sh [install|status|help]

Default action:
  install  Download the latest stable Ventoy release, verify SHA-256,
           install the Linux application under /opt/flash-ventoy, and create
           a Ventoy shortcut on the Desktop and in the Applications menu.
  status   Show the installed Ventoy release and launcher state.
  help     Show this help.

Run from your normal desktop account. A sudo-originated root terminal is
re-executed as its original desktop user so shortcuts are created in the right
home directory. Direct root sessions without an identifiable desktop user are
refused. From a direct root login, run `flash-root-terminal user-shell` first.

USB safety:
  This installer only installs the Ventoy application on the Linux system.
  It does not select, partition, format, or write to any USB drive. USB
  installation is a separate action that you must explicitly start in Ventoy.
USAGE
}

run_as_desktop_user_if_root() {
  [[ "$(id -u)" -eq 0 ]] || return 0

  local original_uid="${SUDO_UID:-}"
  local original_user="${SUDO_USER:-}"
  local passwd_record original_home resolved_user

  [[ -n "$original_uid" && "$original_uid" =~ ^[1-9][0-9]*$ && -n "$original_user" && "$original_user" != root ]] ||
    fail 'A direct root session has no identifiable desktop user. Open a normal-user shell with flash-root-terminal user-shell, then run this installer.'
  command -v runuser >/dev/null 2>&1 || fail 'runuser is required to safely hand off from the root-default terminal.'
  command -v getent >/dev/null 2>&1 || fail 'getent is required to identify the original desktop account.'

  passwd_record="$(getent passwd "$original_uid" || true)"
  [[ -n "$passwd_record" ]] || fail "Could not resolve the originating desktop UID ${original_uid}."
  IFS=: read -r resolved_user _ _ _ _ original_home _ <<< "$passwd_record"
  [[ "$resolved_user" == "$original_user" && -n "$original_home" && "$original_home" == /* && "$original_home" != /root ]] ||
    fail 'The originating sudo account does not resolve to a safe desktop-user home directory.'

  log "Root-default terminal detected; continuing as desktop user ${resolved_user}."
  exec runuser --user "$resolved_user" --preserve-environment -- \
    env HOME="$original_home" USER="$resolved_user" LOGNAME="$resolved_user" \
    bash "$0" "$@"
}

require_user() {
  [[ "$(id -u)" -ne 0 ]] || fail 'Run from a normal desktop-user session.'
  [[ -n "${HOME:-}" && "$HOME" != /root ]] || fail 'A normal desktop-user HOME directory is required.'
}

require_supported_os() {
  [[ -r /etc/os-release ]] || fail 'Cannot identify the operating system.'
  # shellcheck disable=SC1091
  . /etc/os-release
  case "${ID:-}" in
    kali|debian|ubuntu|linuxmint|parrot|pop) ;;
    *)
      case " ${ID_LIKE:-} " in
        *' debian '*|*' ubuntu '*) ;;
        *) fail "This installer supports Kali and Debian-family systems; detected ${PRETTY_NAME:-unknown}." ;;
      esac
      ;;
  esac
  command -v apt-get >/dev/null 2>&1 || fail 'apt-get is required on this Debian-family system.'
}

ensure_dependencies() {
  local -a missing=()
  local cmd
  for cmd in curl python3 tar sha256sum; do
    command -v "$cmd" >/dev/null 2>&1 || missing+=("$cmd")
  done
  if (( ${#missing[@]} == 0 )); then
    return 0
  fi

  log "Installing missing download/verification tools: ${missing[*]}"
  sudo -v || fail 'Administrator authorization was not granted.'
  sudo env DEBIAN_FRONTEND=noninteractive apt-get \
    -o 'DPkg::Lock::Timeout=300' update || fail 'APT metadata refresh failed.'
  sudo env DEBIAN_FRONTEND=noninteractive apt-get \
    -o 'DPkg::Lock::Timeout=300' install -y --no-install-recommends \
    curl python3 tar coreutils || fail 'Required installer dependencies could not be installed.'

  for cmd in curl python3 tar sha256sum; do
    command -v "$cmd" >/dev/null 2>&1 || fail "Required command is still missing after APT installation: ${cmd}"
  done
}

architecture_suffix() {
  case "$(uname -m)" in
    x86_64) printf 'x86_64' ;;
    aarch64|arm64) printf 'aarch64' ;;
    i386|i486|i586|i686) printf 'i386' ;;
    mips64el) printf 'mips64el' ;;
    *) fail "Unsupported CPU architecture: $(uname -m). See Ventoy's Linux GUI support list." ;;
  esac
}

fetch_release_metadata() {
  local api_json="$TMP_DIR/latest-release.json"
  local metadata="$TMP_DIR/release-metadata.tsv"

  log 'Checking the latest stable release from the official Ventoy GitHub repository...'
  curl --fail --location --silent --show-error --retry 3 \
    --retry-connrefused --connect-timeout 15 --max-time 120 \
    --proto '=https' --tlsv1.2 \
    -H 'Accept: application/vnd.github+json' \
    -H 'X-GitHub-Api-Version: 2022-11-28' \
    -H 'User-Agent: FLASH-linux-tools-ventoy-installer' \
    "$UPSTREAM_API" -o "$api_json" || fail 'Could not retrieve Ventoy release metadata.'

  python3 - "$api_json" "$metadata" <<'PY'
import json
import re
import sys
from pathlib import Path

source, destination = map(Path, sys.argv[1:])
try:
    release = json.loads(source.read_text(encoding="utf-8"))
except (OSError, json.JSONDecodeError) as exc:
    raise SystemExit(f"Invalid GitHub release JSON: {exc}")

if release.get("draft") or release.get("prerelease"):
    raise SystemExit("GitHub latest endpoint returned a draft or prerelease.")

tag = release.get("tag_name", "")
match = re.fullmatch(r"v?([0-9][A-Za-z0-9._+-]*)", tag)
if not match:
    raise SystemExit(f"Unexpected Ventoy release tag: {tag!r}")
version = match.group(1)
filename = f"ventoy-{version}-linux.tar.gz"
assets = release.get("assets") or []
asset = next((item for item in assets if item.get("name") == filename), None)
if not asset:
    raise SystemExit(f"The official release does not contain {filename}.")
url = asset.get("browser_download_url", "")
expected_prefix = f"https://github.com/ventoy/Ventoy/releases/download/{tag}/"
if not url.startswith(expected_prefix):
    raise SystemExit("The Linux archive URL does not match the official Ventoy release tag.")

body = release.get("body") or ""
hash_match = re.search(
    rf"(?i)(?<![0-9a-f])([0-9a-f]{{64}})\s+{re.escape(filename)}(?![A-Za-z0-9._-])",
    body,
)
if not hash_match:
    raise SystemExit(f"No SHA-256 digest for {filename} was published in the release notes.")

destination.write_text(
    f"{version}\t{filename}\t{url}\t{hash_match.group(1).lower()}\n",
    encoding="utf-8",
)
PY

  [[ -s "$metadata" ]] || fail 'Ventoy release metadata did not contain a verified download.'
  IFS=$'\t' read -r VENTOY_VERSION ARCHIVE_NAME ARCHIVE_URL EXPECTED_SHA256 < "$metadata"
  [[ -n "$VENTOY_VERSION" && -n "$ARCHIVE_NAME" && -n "$ARCHIVE_URL" && -n "$EXPECTED_SHA256" ]] ||
    fail 'Ventoy release metadata was incomplete.'
}

validate_archive() {
  local archive="$1"
  local version="$2"
  local gui_name="$3"
  python3 - "$archive" "$version" "$gui_name" <<'PY'
import posixpath
import sys
import tarfile
from pathlib import PurePosixPath

archive, version, gui_name = sys.argv[1:]
root = f"ventoy-{version}"
try:
    with tarfile.open(archive, "r:gz") as bundle:
        members = bundle.getmembers()
        if not members:
            raise SystemExit("The Ventoy archive is empty.")
        names = set()
        for member in members:
            path = PurePosixPath(member.name)
            if path.is_absolute() or ".." in path.parts or not path.parts or path.parts[0] != root:
                raise SystemExit(f"Unsafe path in Ventoy archive: {member.name!r}")
            if not (member.isfile() or member.isdir() or member.issym() or member.islnk()):
                raise SystemExit(f"Unsupported special file in Ventoy archive: {member.name!r}")
            if member.issym() or member.islnk():
                target = PurePosixPath(member.linkname)
                base = str(path.parent) if member.issym() else ""
                resolved = PurePosixPath(posixpath.normpath(posixpath.join(base, member.linkname)))
                if target.is_absolute() or ".." in resolved.parts or not resolved.parts or resolved.parts[0] != root:
                    raise SystemExit(f"Unsafe link in Ventoy archive: {member.name!r}")
            names.add(str(path))
except (OSError, tarfile.TarError) as exc:
    raise SystemExit(f"Cannot inspect Ventoy archive: {exc}")

required = {f"{root}/Ventoy2Disk.sh", f"{root}/{gui_name}"}
missing = sorted(required - names)
if missing:
    raise SystemExit("The Ventoy archive is missing required files: " + ", ".join(missing))
PY
}

install_release() {
  local version="$1"
  local source_dir="$2"
  local gui_name="$3"
  local release_dir="${RELEASES_DIR}/${version}"
  local root_marker="$TMP_DIR/root-marker"
  local release_marker="$TMP_DIR/release-marker"
  local temp_link="${INSTALL_ROOT}/.current-${UID}-$$"
  local current_target=''

  printf '%s\n' 'FLASH_VENTOY_MANAGED_ROOT_V1' > "$root_marker"
  printf 'FLASH_VENTOY_RELEASE=%s\n' "$version" > "$release_marker"
  sudo -v || fail 'Administrator authorization was not granted.'

  if sudo test -L "$INSTALL_ROOT"; then
    fail "Refusing to use a symlink at ${INSTALL_ROOT}."
  elif sudo test -e "$INSTALL_ROOT"; then
    sudo test -f "${INSTALL_ROOT}/.flash-ventoy-managed" ||
      fail "${INSTALL_ROOT} already exists and is not marked as FLASH-managed; leaving it untouched."
    sudo grep -Fxq 'FLASH_VENTOY_MANAGED_ROOT_V1' "${INSTALL_ROOT}/.flash-ventoy-managed" ||
      fail "${INSTALL_ROOT} has an unexpected ownership marker; leaving it untouched."
  else
    sudo install -d -o root -g root -m 0755 "$INSTALL_ROOT"
    sudo install -o root -g root -m 0644 "$root_marker" "${INSTALL_ROOT}/.flash-ventoy-managed"
  fi

  if sudo test -L "$RELEASES_DIR"; then
    fail "Refusing to use a symlink at ${RELEASES_DIR}."
  elif sudo test -e "$RELEASES_DIR" && ! sudo test -d "$RELEASES_DIR"; then
    fail "${RELEASES_DIR} exists and is not a directory."
  fi
  sudo install -d -o root -g root -m 0755 "$RELEASES_DIR"

  if sudo test -e "$release_dir"; then
    sudo test -f "${release_dir}/.flash-ventoy-release" ||
      fail "${release_dir} already exists and is not marked as FLASH-managed; leaving it untouched."
    sudo grep -Fxq "FLASH_VENTOY_RELEASE=${version}" "${release_dir}/.flash-ventoy-release" ||
      fail "${release_dir} has an unexpected release marker; leaving it untouched."
    sudo test -x "${release_dir}/Ventoy2Disk.sh" && sudo test -x "${release_dir}/${gui_name}" ||
      fail "The existing Ventoy ${version} installation is incomplete; refusing to overwrite it."
    log "Ventoy ${version} is already installed; reusing the verified local release."
  else
    STAGE_DIR="${RELEASES_DIR}/.staging-${UID}-$$"
    sudo test ! -e "$STAGE_DIR" || fail "Temporary installation path already exists: ${STAGE_DIR}"
    sudo install -d -o root -g root -m 0755 "$STAGE_DIR"
    sudo cp -a "${source_dir}/." "$STAGE_DIR/"
    sudo chmod 0755 "${STAGE_DIR}/Ventoy2Disk.sh" "${STAGE_DIR}/${gui_name}"
    sudo install -o root -g root -m 0644 "$release_marker" "${STAGE_DIR}/.flash-ventoy-release"
    sudo chown -R root:root "$STAGE_DIR"
    sudo mv -- "$STAGE_DIR" "$release_dir" || fail 'Could not publish the verified Ventoy release.'
    STAGE_DIR=''
    log "Installed verified Ventoy ${version} at ${release_dir}."
  fi

  if sudo test -e "$CURRENT_LINK" || sudo test -L "$CURRENT_LINK"; then
    sudo test -L "$CURRENT_LINK" || fail "${CURRENT_LINK} exists and is not a symlink; leaving it untouched."
    current_target="$(sudo readlink -f -- "$CURRENT_LINK" 2>/dev/null || true)"
    [[ "$current_target" == "${RELEASES_DIR}/"* ]] ||
      fail "${CURRENT_LINK} points outside the FLASH-managed releases directory; leaving it untouched."
  fi

  sudo test ! -e "$temp_link" && sudo test ! -L "$temp_link" ||
    fail "Temporary release link already exists: ${temp_link}"
  sudo ln -s "releases/${version}" "$temp_link"
  sudo mv -Tf -- "$temp_link" "$CURRENT_LINK" || {
    sudo rm -f -- "$temp_link"
    fail 'Could not switch the active Ventoy release.'
  }
  log "Active Ventoy release is now ${version}. Previous FLASH-managed releases are retained under ${RELEASES_DIR}."
}

assert_managed_user_file() {
  local path="$1"
  local marker="$2"
  if [[ -e "$path" || -L "$path" ]]; then
    [[ -f "$path" && ! -L "$path" ]] || fail "Refusing to overwrite a non-regular file: ${path}"
    grep -Fqx "$marker" "$path" || fail "Refusing to overwrite an existing file not created by this installer: ${path}"
  fi
}

create_shortcuts() {
  local gui_suffix="$1"
  local launcher_dir="${HOME}/.local/bin"
  local applications_dir="${HOME}/.local/share/applications"
  local launcher="${launcher_dir}/${LAUNCHER_NAME}"
  local app_entry="${applications_dir}/flash-ventoy.desktop"
  local desktop_dir=''
  local desktop_entry=''
  local wrapper_tmp="$TMP_DIR/${LAUNCHER_NAME}"
  local desktop_tmp="$TMP_DIR/flash-ventoy.desktop"

  if command -v xdg-user-dir >/dev/null 2>&1; then
    desktop_dir="$(xdg-user-dir DESKTOP 2>/dev/null || true)"
  fi
  [[ -n "$desktop_dir" ]] || desktop_dir="${HOME}/Desktop"
  desktop_entry="${desktop_dir}/Ventoy.desktop"

  assert_managed_user_file "$launcher" "$LAUNCHER_MARKER"
  assert_managed_user_file "$app_entry" 'X-Flash-Managed=true'
  assert_managed_user_file "$desktop_entry" 'X-Flash-Managed=true'

  mkdir -p "$launcher_dir" "$applications_dir" "$desktop_dir"
  cat > "$wrapper_tmp" <<'LAUNCHER'
#!/usr/bin/env bash
# FLASH_VENTOY_MANAGED_LAUNCHER
set -Eeuo pipefail

readonly CURRENT_LINK='/opt/flash-ventoy/current'
fail() { printf '[FLASH][VENTOY][ERROR] %s\n' "$*" >&2; exit 1; }

VENTOY_DIR="$(readlink -f -- "$CURRENT_LINK" 2>/dev/null || true)"
[[ -n "$VENTOY_DIR" && -d "$VENTOY_DIR" ]] || fail 'Ventoy is not installed. Run install-flash-ventoy-kali.sh first.'
case "$VENTOY_DIR" in
  /opt/flash-ventoy/releases/*) ;;
  *) fail 'The active Ventoy path is outside the FLASH-managed release directory.' ;;
esac

case "$(uname -m)" in
  x86_64) GUI_SUFFIX='x86_64' ;;
  aarch64|arm64) GUI_SUFFIX='aarch64' ;;
  i386|i486|i586|i686) GUI_SUFFIX='i386' ;;
  mips64el) GUI_SUFFIX='mips64el' ;;
  *) fail "Unsupported CPU architecture: $(uname -m)" ;;
esac
GUI="${VENTOY_DIR}/VentoyGUI.${GUI_SUFFIX}"
[[ -x "$GUI" ]] || fail "The Ventoy GUI for this architecture is missing: ${GUI}"
cd -- "$VENTOY_DIR"

if [[ "$(id -u)" -eq 0 ]]; then
  exec "$GUI"
fi
command -v sudo >/dev/null 2>&1 || fail 'sudo is required to run the Ventoy disk-management GUI.'
# Preserve the active graphical session so the privileged GUI can connect to
# X11 or native Wayland. Authentication remains the normal sudo password flow.
exec sudo -E -- "$GUI"
LAUNCHER
  chmod 0755 "$wrapper_tmp"
  install -m 0755 "$wrapper_tmp" "$launcher"

  python3 - "$launcher" "$desktop_tmp" <<'PY'
import sys
from pathlib import Path

launcher, destination = map(Path, sys.argv[1:])
quoted = '"' + str(launcher).replace("\\", "\\\\").replace('"', '\\"') + '"'
content = "\n".join([
    "[Desktop Entry]",
    "Type=Application",
    "Name=Ventoy",
    "GenericName=Bootable USB Creator",
    "Comment=Create and manage Ventoy bootable USB media",
    "Icon=drive-removable-media",
    f"Exec={quoted}",
    "TryExec=/opt/flash-ventoy/current/Ventoy2Disk.sh",
    "Terminal=true",
    "StartupNotify=true",
    "Categories=System;Utility;",
    "X-Flash-Managed=true",
    "",
])
destination.write_text(content, encoding="utf-8")
PY
  install -m 0755 "$desktop_tmp" "$app_entry"
  install -m 0755 "$desktop_tmp" "$desktop_entry"

  if command -v desktop-file-validate >/dev/null 2>&1; then
    desktop-file-validate "$app_entry" || fail 'Ventoy application-menu entry failed desktop-file validation.'
  fi
  if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$applications_dir" >/dev/null 2>&1 || true
  fi
  if command -v gio >/dev/null 2>&1; then
    gio set "$desktop_entry" metadata::trusted true >/dev/null 2>&1 || warn 'Could not set the desktop trusted metadata; use the desktop context menu to allow launching.'
  fi

  log "Desktop shortcut created: ${desktop_entry}"
  log "Application-menu entry created: ${app_entry}"
}

show_status() {
  local active=''
  local marker=''
  local desktop_dir=''
  if [[ -L "$CURRENT_LINK" ]]; then
    active="$(readlink -f -- "$CURRENT_LINK" 2>/dev/null || true)"
  fi
  if [[ -n "$active" && "$active" == "${RELEASES_DIR}/"* && -f "${active}/.flash-ventoy-release" ]]; then
    marker="$(<"${active}/.flash-ventoy-release")"
    printf 'Ventoy: %s\n' "${marker#FLASH_VENTOY_RELEASE=}"
    printf 'Install: %s\n' "$active"
  else
    printf 'Ventoy: not installed\n'
    return 1
  fi
  [[ -x "${HOME}/.local/bin/${LAUNCHER_NAME}" ]] && printf 'Launcher: installed\n' || printf 'Launcher: missing\n'
  if command -v xdg-user-dir >/dev/null 2>&1; then
    desktop_dir="$(xdg-user-dir DESKTOP 2>/dev/null || true)"
  fi
  [[ -n "$desktop_dir" ]] || desktop_dir="${HOME}/Desktop"
  [[ -f "${desktop_dir}/Ventoy.desktop" ]] && printf 'Desktop shortcut: installed\n' || printf 'Desktop shortcut: missing\n'
}

main() {
  local action="${1:-install}"
  case "$action" in
    help|-h|--help)
      usage
      return 0
      ;;
    status)
      run_as_desktop_user_if_root "$@"
      require_user
      show_status
      return
      ;;
    install)
      run_as_desktop_user_if_root "$@"
      ;;
    *)
      usage >&2
      fail "Unknown action: ${action}"
      ;;
  esac
  shift || true
  (( $# == 0 )) || fail "Unexpected arguments: $*"

  require_user
  command -v sudo >/dev/null 2>&1 || fail 'sudo is required to install the application under /opt.'
  require_supported_os
  ensure_dependencies
  TMP_DIR="$(mktemp -d -t flash-ventoy.XXXXXXXX)"
  local gui_suffix gui_name archive source_dir
  gui_suffix="$(architecture_suffix)"
  gui_name="VentoyGUI.${gui_suffix}"
  fetch_release_metadata
  archive="${TMP_DIR}/${ARCHIVE_NAME}"

  log "Downloading Ventoy ${VENTOY_VERSION} (${ARCHIVE_NAME})..."
  curl --fail --location --silent --show-error --retry 3 \
    --retry-connrefused --connect-timeout 15 --max-time 600 \
    --proto '=https' --tlsv1.2 "$ARCHIVE_URL" -o "$archive" || fail 'Ventoy archive download failed.'

  log 'Verifying the archive SHA-256 digest...'
  printf '%s  %s\n' "$EXPECTED_SHA256" "$archive" | sha256sum --check --status ||
    fail 'Ventoy archive SHA-256 verification failed; nothing was installed.'

  validate_archive "$archive" "$VENTOY_VERSION" "$gui_name" || fail 'Ventoy archive validation failed; nothing was installed.'
  tar -xzf "$archive" -C "$TMP_DIR" --no-same-owner
  source_dir="${TMP_DIR}/ventoy-${VENTOY_VERSION}"
  [[ -d "$source_dir" ]] || fail 'Expected Ventoy archive directory was not extracted.'
  chmod 0755 "${source_dir}/Ventoy2Disk.sh" "${source_dir}/${gui_name}"

  install_release "$VENTOY_VERSION" "$source_dir" "$gui_name"
  create_shortcuts "$gui_suffix"
  printf '\nVentoy %s is installed. Open Ventoy from your Desktop or Applications menu.\n' "$VENTOY_VERSION"
  printf 'USB drives are untouched; choose and confirm a target drive only inside Ventoy.\n'
}

main "$@"