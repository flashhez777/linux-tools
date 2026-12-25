#!/data/data/com.termux/files/usr/bin/bash
# FLASH Windows 10-style setup for CUBOT Note 9 / Android 11.
# Runs entirely on the Android device inside Termux; no host PC, ADB or .bat.
# Downloads and verifies the signed launcher APK before opening Android Package Installer.
# Android package/Home-role/permission prompts remain user-approved.

ACTION="--install"
if [ "$#" -gt 0 ]; then ACTION="$1"; fi
set -Eeuo pipefail

APP_ID="com.flashhez777.win10launcher.termux"
APP_ACTIVITY="com.flashhez777.win10launcher.MainActivity"
APK_NAME="FLASH-Windows10-TermuxLauncher.apk"
RELEASE_TAG="win10-android-termux-v1"
RELEASE_API="https://api.github.com/repos/flashhez777/linux-tools/releases/tags/$RELEASE_TAG"
CONFIG_DIR="$HOME/.config/flash-win10-android11-cubot-note9-termux"
CACHE_DIR="$HOME/.cache/flash-win10-android11-cubot-note9-termux"
PROFILE_BACKUP="$CONFIG_DIR/android-settings.tsv"
APK_PATH="$CACHE_DIR/$APK_NAME"
RELEASE_JSON="$CACHE_DIR/release.json"
RELEASE_META="$CACHE_DIR/release.tsv"


PRIV_MODE="none"
say()  { printf '%s\n' "$*"; }
info() { say "[INFO] $*"; }
ok()   { say "[ OK ] $*"; }
warn() { say "[WARN] $*" >&2; }
die()  { say "[ERROR] $*" >&2; exit 1; }

usage() {
  cat <<'USAGE'
FLASH Windows 10 Android 11 setup — native Termux installer

Usage:
  bash flash-win10-android11-cubot-note9-termux.sh [option]

Options:
  --install, --auto, --apply  Download, verify, install and configure the launcher
  --status                    Show the device, launcher and privilege state
  --tune                      Apply the reversible Android profile (root/Shizuku only)
  --restore                   Restore saved settings and wallpaper where a backup exists
  --help                      Show this help

Default action:
  --install

Install behavior:
  1. Verify this is a CUBOT Note 9 running Android 11 / API 30.
  2. Install missing Termux packages (curl, Python, coreutils, termux-tools).
  3. Download the Termux-specific Android launcher from the GitHub release.
  4. Verify the release asset's GitHub SHA-256 digest and exact asset URL.
  5. Open Android Package Installer and wait for Android to confirm installation.
  6. Launch the Windows-style Home app. It requests the Android Home role and
     wallpaper-read permission through ordinary Android system dialogs.
  7. Apply a Windows 10-inspired Home + Lock wallpaper and Windows app tiles.
  8. Apply the reversible settings profile only when UID-0 root or Shizuku is
     actually authorized. No fake root claims and no blind system writes.

Android still requires approval for APK installation, "install unknown apps" if
not already allowed, the default Home app role, and wallpaper-read permission.
If wallpaper-read permission is declined, the wallpaper can still be applied,
but the original wallpaper backup/restore feature is unavailable.

Without root/Shizuku, Android does not let Termux silently change protected global
animation settings, system applications, status/notification shade, Quick Settings,
Settings, Recents, system icons or framework UI. Those remain Android/CUBOT UI.
This installer does not unlock the bootloader, erase data, flash firmware, disable
security, remove apps, or attempt to obtain root.
USAGE
}

is_android() {
  command -v getprop >/dev/null 2>&1 &&
    [ -n "$(getprop ro.build.version.release 2>/dev/null || true)" ]
}

getprop_value() {
  getprop "$1" 2>/dev/null | tr -d '\r' | tail -n 1
}

verify_target() {
  local manufacturer model device product release api identity lower
  manufacturer="$(getprop_value ro.product.manufacturer)"
  model="$(getprop_value ro.product.model)"
  device="$(getprop_value ro.product.device)"
  product="$(getprop_value ro.build.product)"
  release="$(getprop_value ro.build.version.release)"
  api="$(getprop_value ro.build.version.sdk)"
  identity="$manufacturer $model $device $product"
  lower="$(printf '%s' "$identity" | tr '[:upper:]' '[:lower:]')"

  case "$lower" in
    *cubot*note*9*) ;;
    *) die "Target mismatch: expected CUBOT Note 9, detected '$identity'. No device changes were made." ;;
  esac
  [ "$release" = "11" ] || die "Expected Android 11, detected '$release'. No device changes were made."
  [ "$api" = "30" ] || die "Expected Android API 30, detected '$api'. No device changes were made."
  ok "Verified target: $identity — Android $release / API $api."
}

install_termux_package_if_missing() {
  local command_name="$1" package_name="$2"
  if command -v "$command_name" >/dev/null 2>&1; then
    return 0
  fi
  command -v pkg >/dev/null 2>&1 || die "Termux pkg manager is unavailable; cannot install $package_name."
  info "Installing missing Termux package: $package_name"
  pkg install -y "$package_name" || die "Could not install Termux package $package_name."
  command -v "$command_name" >/dev/null 2>&1 || die "$package_name installed but $command_name is still unavailable."
}

ensure_dependencies() {
  install_termux_package_if_missing curl curl
  install_termux_package_if_missing python3 python
  install_termux_package_if_missing sha256sum coreutils
  install_termux_package_if_missing termux-open termux-tools
  command -v pm >/dev/null 2>&1 || die "Android Package Manager command 'pm' is unavailable in this Termux environment."
  command -v am >/dev/null 2>&1 || die "Android Activity Manager command 'am' is unavailable in this Termux environment."
}

package_installed() {
  local result
  result="$(pm path "$APP_ID" 2>/dev/null || true)"
  case "$result" in
    *package:*) return 0 ;;
  esac
  result="$(cmd package path "$APP_ID" 2>/dev/null || true)"
  case "$result" in
    *package:*) return 0 ;;
    *) return 1 ;;
  esac
}

download_launcher() {
  local url digest expected_size actual_size actual_hash
  info "Fetching release metadata for $RELEASE_TAG..."
  curl -fsSL --retry 3 --connect-timeout 15 --proto '=https' --tlsv1.2 \
    -H 'Accept: application/vnd.github+json' \
    -H 'User-Agent: FLASH-Termux-Android-Installer' \
    "$RELEASE_API" -o "$RELEASE_JSON" || die "Could not download GitHub release metadata."

  python3 - "$RELEASE_JSON" "$RELEASE_META" <<'PY'
import json
import re
import sys

metadata_path = sys.argv[2]
try:
    with open(sys.argv[1], "r", encoding="utf-8") as handle:
        release = json.load(handle)
    if release.get("tag_name") != "win10-android-termux-v1":
        raise ValueError("unexpected release tag")
    matches = [
        item for item in release.get("assets", [])
        if item.get("name") == "FLASH-Windows10-TermuxLauncher.apk"
    ]
    if len(matches) != 1:
        raise ValueError("expected exactly one Termux launcher APK asset")
    asset = matches[0]
    url = asset.get("browser_download_url", "")
    digest = asset.get("digest", "")
    size = int(asset.get("size", 0))
    expected_url = (
        "https://github.com/flashhez777/linux-tools/releases/download/"
        "win10-android-termux-v1/FLASH-Windows10-TermuxLauncher.apk"
    )
    if url != expected_url:
        raise ValueError("APK asset URL does not match the official repository release")
    if not re.fullmatch(r"sha256:[0-9a-fA-F]{64}", digest):
        raise ValueError("GitHub release metadata does not contain a valid SHA-256 digest")
    if size < 1024:
        raise ValueError("APK asset size is missing or implausibly small")
    with open(metadata_path, "w", encoding="ascii") as output:
        output.write(url + "\t" + digest.lower() + "\t" + str(size) + "\n")
except Exception as error:
    print("Release metadata rejected: " + str(error), file=sys.stderr)
    sys.exit(1)
PY
  [ -s "$RELEASE_META" ] || die "Could not validate Termux launcher release metadata."

  IFS=$'\t' read -r url digest expected_size < "$RELEASE_META"
  curl -fsSL --retry 3 --connect-timeout 15 --proto '=https' --tlsv1.2 \
    "$url" -o "$APK_PATH.part" || die "Termux launcher APK download failed."

  actual_size="$(wc -c < "$APK_PATH.part" | tr -d ' ')"
  [ "$actual_size" = "$expected_size" ] || {
    rm -f "$APK_PATH.part"
    die "APK size mismatch: expected $expected_size bytes, received $actual_size."
  }
  actual_hash="$(sha256sum "$APK_PATH.part" | awk '{print $1}')"
  [ "$actual_hash" = "$(printf '%s' "$digest" | sed 's/^sha256://')" ] || {
    rm -f "$APK_PATH.part"
    die "APK SHA-256 mismatch; refusing installation."
  }
  mv -f "$APK_PATH.part" "$APK_PATH"
  chmod 600 "$APK_PATH" 2>/dev/null || true
  ok "Termux launcher downloaded and SHA-256 verified: $actual_hash"
}

wait_for_installation() {
  local elapsed=0 timeout=180
  while [ "$elapsed" -lt "$timeout" ]; do
    if package_installed; then
      return 0
    fi
    sleep 1
    elapsed=$((elapsed + 1))
  done
  package_installed
}

run_package_installer() {
  if package_installed; then
    info "The FLASH Termux launcher is already installed; skipping package installation."
    return 0
  fi
  download_launcher
  info "Opening Android Package Installer..."
  termux-open --view --content-type application/vnd.android.package-archive "$APK_PATH" ||
    die "Could not open Android Package Installer. Open this APK manually: $APK_PATH"
  ok "Android Package Installer opened."
  info "Approve the installation on Android. Allow Termux to install unknown apps if Android asks."
  info "Waiting up to 180 seconds for Package Manager confirmation..."
  if ! wait_for_installation; then
    warn "Android has not yet confirmed the launcher installation."
    say "Finish the Android install prompt, return to Termux, and rerun:"
    say "bash $0 --install"
    return 2
  fi
  ok "Android Package Manager confirms $APP_ID is installed."
}

detect_privileges() {
  local uid result
  uid="$(id -u 2>/dev/null || echo 99999)"
  if [ "$uid" = "0" ]; then
    PRIV_MODE="root"
    ok "Running with UID 0."
    return 0
  fi
  if command -v su >/dev/null 2>&1; then
    result="$(su -c 'id -u' 2>/dev/null | tail -n 1 || true)"
    if [ "$result" = "0" ]; then
      PRIV_MODE="root"
      ok "Magisk/root authorization confirmed (UID 0)."
      return 0
    fi
  fi
  if command -v rish >/dev/null 2>&1; then
    result="$(rish -c 'id -u' 2>/dev/null | tail -n 1 || true)"
    if [ "$result" = "2000" ]; then
      PRIV_MODE="shizuku"
      ok "Authorized Shizuku shell detected (UID 2000; not full root)."
      return 0
    fi
  fi
  PRIV_MODE="none"
  warn "No root or Shizuku shell was authorized; protected Android settings will not be modified."
  return 1
}

run_privileged() {
  local command_text="$1"
  case "$PRIV_MODE" in
    root)
      if [ "$(id -u 2>/dev/null || echo 99999)" = "0" ]; then
        bash -c "$command_text"
      else
        su -c "$command_text"
      fi
      ;;
    shizuku)
      rish -c "$command_text"
      ;;
    *) return 126 ;;
  esac
}

settings_get() {
  run_privileged "settings get $1 $2" 2>/dev/null | tr -d '\r' | tail -n 1
}
settings_put() {
  run_privileged "settings put $1 $2 $3" >/dev/null 2>&1
}
settings_delete() {
  run_privileged "settings delete $1 $2" >/dev/null 2>&1
}

is_allowed_setting() {
  case "$1:$2" in
    global:window_animation_scale|global:transition_animation_scale|global:animator_duration_scale|\
    global:development_settings_enabled|global:always_finish_activities|global:background_process_limit|\
    global:force_gpu_rendering|global:force_msaa|global:disable_overlays|secure:ui_night_mode|\
    system:show_touches|system:pointer_location|system:show_key_presses)
      return 0 ;;
    *) return 1 ;;
  esac
}

save_profile_backup() {
  local spec namespace key desired value
  [ -s "$PROFILE_BACKUP" ] && {
    info "Keeping the original first-run settings backup: $PROFILE_BACKUP"
    return 0
  }
  local temporary="$PROFILE_BACKUP.tmp.$$"
  : > "$temporary" || return 1
  chmod 600 "$temporary" 2>/dev/null || true
  for spec in \
    'global:window_animation_scale:0' \
    'global:transition_animation_scale:0' \
    'global:animator_duration_scale:0' \
    'global:development_settings_enabled:1' \
    'global:always_finish_activities:0' \
    'global:background_process_limit:-1' \
    'global:force_gpu_rendering:0' \
    'global:force_msaa:0' \
    'global:disable_overlays:0' \
    'secure:ui_night_mode:1' \
    'system:show_touches:0' \
    'system:pointer_location:0' \
    'system:show_key_presses:0'; do
    IFS=':' read -r namespace key desired <<< "$spec"
    value="$(settings_get "$namespace" "$key" || true)"
    [ -n "$value" ] || value="null"
    printf '%s\t%s\t%s\n' "$namespace" "$key" "$value" >> "$temporary"
  done
  mv -f "$temporary" "$PROFILE_BACKUP" || return 1
  ok "Original Android settings backed up."
}

apply_one_setting() {
  local namespace="$1" key="$2" desired="$3" actual
  settings_put "$namespace" "$key" "$desired" || {
    warn "Android denied $namespace.$key."
    return 1
  }
  actual="$(settings_get "$namespace" "$key" || true)"
  if [ "$actual" = "$desired" ] || { [ "$desired" = "0" ] && [ "$actual" = "0.0" ]; }; then
    ok "$namespace.$key = $desired"
    return 0
  fi
  warn "$namespace.$key read-back '$actual' did not match '$desired'."
  return 1
}

apply_profile() {
  local failed=0 key spec namespace desired
  if [ "$PRIV_MODE" = "none" ]; then
    warn "Tuning skipped: Android requires root or authorized Shizuku for these protected settings."
    return 0
  fi
  save_profile_backup || die "Could not back up Android settings; refusing to tune."
  for key in window_animation_scale transition_animation_scale animator_duration_scale; do
    apply_one_setting global "$key" 0 || failed=1
  done
  for spec in \
    'global:development_settings_enabled:1' \
    'global:always_finish_activities:0' \
    'global:background_process_limit:-1' \
    'global:force_gpu_rendering:0' \
    'global:force_msaa:0' \
    'global:disable_overlays:0' \
    'secure:ui_night_mode:1' \
    'system:show_touches:0' \
    'system:pointer_location:0' \
    'system:show_key_presses:0'; do
    IFS=':' read -r namespace key desired <<< "$spec"
    apply_one_setting "$namespace" "$key" "$desired" || failed=1
  done
  run_privileged 'cmd uimode night no' >/dev/null 2>&1 || warn "Light system mode command was rejected by this OEM build."
  if [ "$failed" -eq 0 ]; then
    ok "Allowlisted Android profile applied and read-back verified."
  else
    warn "Some OEM-protected settings were rejected; original backups were retained."
  fi
  return 0
}

restore_profile() {
  local namespace key value failed=0
  [ "$PRIV_MODE" != "none" ] || {
    warn "Protected settings restore requires root or authorized Shizuku."
    return 1
  }
  [ -s "$PROFILE_BACKUP" ] || {
    warn "No saved Android settings backup exists."
    return 0
  }
  while IFS=$'\t' read -r namespace key value; do
    is_allowed_setting "$namespace" "$key" || { failed=1; continue; }
    if [ "$value" = "null" ] || [ -z "$value" ]; then
      settings_delete "$namespace" "$key" || failed=1
    else
      [[ "$value" =~ ^-?[0-9]+([.][0-9]+)?$ ]] || { failed=1; continue; }
      settings_put "$namespace" "$key" "$value" || failed=1
    fi
  done < "$PROFILE_BACKUP"

  local saved_night
  saved_night="$(awk -F '\t' '$1=="secure" && $2=="ui_night_mode"{print $3}' "$PROFILE_BACKUP")"
  case "$saved_night" in
    1) run_privileged 'cmd uimode night no' >/dev/null 2>&1 || failed=1 ;;
    2) run_privileged 'cmd uimode night yes' >/dev/null 2>&1 || failed=1 ;;
    *) run_privileged 'cmd uimode night auto' >/dev/null 2>&1 || failed=1 ;;
  esac
  if [ "$failed" -eq 0 ]; then
    rm -f "$PROFILE_BACKUP"
    ok "Saved Android settings restored."
    return 0
  fi
  warn "Some settings could not be restored; backup retained at $PROFILE_BACKUP."
  return 1
}

launch_launcher() {
  local output
  output="$(am start -n "$APP_ID/$APP_ACTIVITY" 2>&1)" || {
    warn "Explicit launcher start failed: $output"
    if command -v monkey >/dev/null 2>&1; then
      monkey -p "$APP_ID" 1 >/dev/null 2>&1 || return 1
    else
      return 1
    fi
  }
  ok "FLASH Windows 10 launcher started."
  info "Android will now show Home-role and wallpaper-read consent dialogs as needed."
}

show_status() {
  say "Manufacturer : $(getprop_value ro.product.manufacturer)"
  say "Model        : $(getprop_value ro.product.model)"
  say "Android      : $(getprop_value ro.build.version.release) / API $(getprop_value ro.build.version.sdk)"
  if package_installed; then
    say "Launcher     : installed ($APP_ID)"
  else
    say "Launcher     : not installed"
  fi
  say "Home         : $(cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME 2>/dev/null | tr -d '\r' | tail -n 1)"
  say "Privileges   : $PRIV_MODE"
  say "Backup       : $PROFILE_BACKUP"
}

restore_launcher() {
  if package_installed; then
    am start -n "$APP_ID/$APP_ACTIVITY" -a com.flashhez777.win10launcher.RESTORE_WALLPAPER >/dev/null 2>&1 ||
      warn "Could not start the launcher's wallpaper restore action."
  else
    warn "FLASH launcher is not installed; no launcher wallpaper backup can be restored."
  fi
  am start -a android.settings.HOME_SETTINGS >/dev/null 2>&1 ||
    warn "Open Settings > Apps > Default apps > Home app to select the previous launcher."
}

install_everything() {
  ensure_dependencies
  verify_target
  detect_privileges || true

  local install_rc=0
  run_package_installer || install_rc=$?
  [ "$install_rc" -eq 0 ] || return "$install_rc"

  apply_profile
  launch_launcher || die "The launcher package is installed, but Android could not start its activity."
  say ""
  ok "Termux-side installation and launcher deployment completed."
  if [ "$PRIV_MODE" = "none" ]; then
    warn "Animation scales and protected system theme settings were not changed without root/Shizuku."
    say "To disable animations manually: Settings > System > Developer options > Window/Transition/Animator duration scale > Animation off."
  fi
  say "To inspect: bash $0 --status"
  say "To restore saved changes: bash $0 --restore"
  say "Android's status bar, notification shade, Quick Settings, Settings and other system framework screens remain OEM Android."
  return 0
}

case "$ACTION" in
  --help|-h) usage; exit 0 ;;
esac
is_android || die "Run this installer inside Termux on Android."
[ "$#" -le 1 ] || die "Only one action may be supplied. Run with --help."
mkdir -p "$CONFIG_DIR" "$CACHE_DIR"
chmod 700 "$CONFIG_DIR" "$CACHE_DIR" 2>/dev/null || true
case "$ACTION" in
  --status)
    verify_target
    ensure_dependencies
    detect_privileges || true
    show_status
    ;;
  --install|--auto|--apply)
    install_everything
    ;;
  --tune)
    ensure_dependencies
    verify_target
    detect_privileges || true
    apply_profile
    ;;
  --restore)
    ensure_dependencies
    verify_target
    detect_privileges || true
    restore_launcher
    restore_profile || true
    ;;
  *)
    die "Unknown option: $ACTION. Run with --help."
    ;;
esac
