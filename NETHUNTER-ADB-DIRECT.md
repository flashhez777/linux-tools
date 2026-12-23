# FLASH NetHunter Direct ADB

## Purpose

Open an interactive Kali NetHunter chroot terminal on a Linux PC over USB, using Android Debug Bridge directly. This method does **not** use SSH, Termux, a phone-side TCP server, or an SSH password/key.

## Requirements

- Android phone running a **rooted NetHunter Lite or NetHunter Full** installation.
- Working Magisk/su root access.
- Kali chroot installed and available through the NetHunter app's Chroot Manager.
- Android Developer options and USB debugging enabled.
- USB debugging authorization accepted on the phone.

NetHunter Rootless is not compatible with this direct-chroot method. Kali's Rootless edition hosts its userspace through Termux; without Termux, its Kali environment is not available to ADB as a native Android chroot.

## Install and connect

Connect the phone to the PC, unlock it, accept the USB debugging prompt, and run on Kali/Linux:

```bash
curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-nethunter-adb-direct.sh | bash
```

The installer:
1. Installs ADB if it is missing (using apt).
2. Downloads and validates the current CLI script.
3. Installs `~/.local/bin/nethunter-adb`.
4. Checks that exactly one authorized Android device is connected.
5. Checks Android root access through `su`.
6. Locates NetHunter's `bootkali_login` launcher.
7. Opens the interactive chroot terminal using `adb shell -tt su -c`.

Approve the Magisk root request on the phone if it appears.

## Commands

```bash
nethunter-adb          # open NetHunter
nethunter-adb check    # verify USB, root, and chroot launcher
nethunter-adb status   # list ADB devices
nethunter-adb update   # update the CLI
nethunter-adb help     # display help
```

To leave the remote shell, type `exit`.

## Troubleshooting

**No authorized device:** enable USB debugging, reconnect the cable, unlock the phone, and accept its RSA authorization prompt.

**Root was not granted:** unlock the phone and approve the Magisk/su prompt. This method cannot elevate an unrooted Android device.

**bootkali_login not found:** open the NetHunter app, visit Chroot Manager, and ensure the Kali chroot is installed and mounted. The script does not create, flash, or modify the chroot.

**Rootless edition:** this method will not work with Rootless. Keep the supported Termux-based Rootless workflow or move to a rooted NetHunter Lite/Full setup that is supported by the device.

## Security model

- ADB is carried over the physical USB connection.
- No TCP listener is opened on the phone.
- No SSH daemon, SSH credential, or password is configured.
- The script only invokes NetHunter's existing launcher; it does not change Android boot, root, or chroot configuration.
- Android debugging and root approvals remain explicit user-controlled security gates.
