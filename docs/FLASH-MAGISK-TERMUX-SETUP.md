# FLASH Magisk + Termux Setup

## Purpose

\`flash-magisk-termux-setup.sh\` prepares Termux, downloads the current Magisk APK only from the official \`topjohnwu/Magisk\` GitHub release, opens Android's package installer, and can verify root after Magisk has been installed for the device.

It does **not** make an unrooted phone root automatically. Termux cannot unlock a bootloader, grant itself Magisk superuser access, determine the correct boot partition safely from a model name, or flash a device-specific image.

## Install and run

Open Termux and run:

\`\`\`bash
pkg install -y curl
curl -fsSL --retry 3 --proto '=https' --tlsv1.2 \\
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-magisk-termux-setup.sh \\
  -o "$HOME/flash-magisk-termux-setup.sh" &&
chmod 700 "$HOME/flash-magisk-termux-setup.sh" &&
bash "$HOME/flash-magisk-termux-setup.sh" --setup
\`\`\`

The setup action:

1. Updates Termux package indexes.
2. Installs \`curl\`, \`python\`, \`termux-tools\`, and \`openssl-tool\`.
3. Reads the latest release metadata from the official Magisk GitHub API.
4. Accepts only an APK asset whose download URL is HTTPS and hosted at the expected official GitHub release path.
5. Downloads the APK and verifies GitHub's published SHA-256 digest when available.
6. Saves the APK in Termux's private cache and opens Android's package installer. Confirm installation on the device.

## Initial Magisk installation

Follow the [official Magisk installation guide](https://topjohnwu.github.io/Magisk/install).

1. Confirm that the device and bootloader support unlocking. Back up important data first. Bootloader unlocking commonly factory-resets the phone.
2. Obtain stock firmware matching the exact device and currently installed build.
3. Use the Magisk app to patch the correct image. Depending on the device and Android release, this may be \`boot.img\`, \`init_boot.img\`, \`vendor_boot.img\`, or a recovery image.
4. Transfer the patched image and follow the manufacturer's/device-specific flashing instructions.
5. Reboot and complete any setup requested by Magisk.

Never flash an image patched for another phone or firmware build. A model name alone is not enough to establish compatibility.

The script intentionally does not run \`fastboot flashing unlock\`, \`fastboot flash\`, \`dd\`, \`flash_image\`, or raw block-device writes. It cannot safely choose the target partition for every OEM/device.

## Verify root from Termux

After the device-specific installation and reboot:

\`\`\`bash
bash "$HOME/flash-magisk-termux-setup.sh" --verify-root
\`\`\`

Approve Termux in Magisk when prompted. A successful verification reports UID \`0\`. Use \`--status\` for a read-only device and app report; it does not request superuser access.

## Limits and recovery

- A Termux package install alone cannot enable root on Android.
- Magisk root access requires an already supported and correctly patched device setup.
- A failed boot or boot loop must be recovered using the manufacturer's official firmware/recovery process. Do not guess a partition or flash a random image.
- Keep an exact copy of the matching stock firmware before modifying the boot image.
