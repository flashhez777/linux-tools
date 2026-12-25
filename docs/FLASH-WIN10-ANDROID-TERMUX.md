# FLASH Windows 10-style Android setup from Termux

This installer runs on the Android device itself. It does not use a Windows .bat,
host-side PowerShell, USB debugging, a PC, or ADB.

## One-command installation

Run inside Termux on a CUBOT Note 9 running Android 11 / API 30:

    curl -fsSL --retry 3 --proto '=https' --tlsv1.2 \
      https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-win10-android11-cubot-note9-termux.sh \
      -o "$HOME/flash-win10-android11-cubot-note9-termux.sh" &&
    chmod 700 "$HOME/flash-win10-android11-cubot-note9-termux.sh" &&
    bash "$HOME/flash-win10-android11-cubot-note9-termux.sh" --install

The script verifies the exact device and Android release, installs missing Termux
dependencies, downloads the Termux-specific launcher APK from the GitHub release,
validates release metadata and the SHA-256 digest, opens Android Package Installer,
waits for package installation to be visible, and launches the app.

## Android prompts

Android requires explicit confirmation for installing APKs from Termux and may
require enabling Allow from this source. The launcher then asks Android to grant
the Home role and requests wallpaper-read permission so it can back up the
previous wallpaper. The launcher still applies the Windows wallpaper if the
backup permission is declined, but the original wallpaper cannot then be restored.

## What changes

- Windows 10 / Metro-style Home launcher with installed-app tiles.
- Windows 10-inspired wallpaper on Home and Lock screens.
- Windows-colored launcher status/navigation bars.
- Android Light mode and animation-scale profile only when authorized root or
  Shizuku can perform the protected settings writes.
- Original wallpaper backup and restore when Android grants wallpaper-read access.
- First-run settings backup and a --restore path for changes this script makes.

## Limits

Android 11 does not let an ordinary Termux application silently set itself as
the default Home app, install APKs without user approval, or change protected
global settings. The Android role, installer, and permission dialogs are part
of the platform security model. Without root or Shizuku, animation scale changes
must be made manually under Developer options.

The Android status bar/notification shade, Quick Settings, Settings, Recents,
system dialogs, system icons, and framework/lock-screen UI are not replaced.
This is a Home/appearance setup, not a custom ROM or full Android-to-Windows
conversion. The installer does not unlock the bootloader, wipe data, flash a
boot image, remove packages, disable security, or claim to install root.

## Commands

- --install / --auto: install and configure the launcher.
- --status: display device, launcher, Home-role and privilege information.
- --tune: apply the reversible settings profile when root/Shizuku is authorized.
- --restore: restore saved settings and the original wallpaper when it was backed up.

Termux installer: flash-win10-android11-cubot-note9-termux.sh

Launcher package: com.flashhez777.win10launcher.termux

Release tag: win10-android-termux-v1
