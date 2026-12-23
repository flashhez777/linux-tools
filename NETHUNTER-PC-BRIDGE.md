# FLASH NetHunter PC Bridge

Connect a Kali/Linux PC to Kali NetHunter on Android with a live SSH terminal over USB. ADB forwards the PC connection to the phone's localhost-only SSH listener.

## Install on the PC

    curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-nethunter-pc-bridge.sh | bash

## One-time phone setup

Inside the NetHunter/Termux terminal:

    nh -r
    passwd kali
    curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-nethunter-phone-ssh.sh -o /tmp/flash-nethunter-phone-ssh.sh
    bash /tmp/flash-nethunter-phone-ssh.sh

## Connect from the PC

    ~/.local/bin/nethunter-connect

Other commands: `~/.local/bin/nethunter-connect status` and `~/.local/bin/nethunter-connect stop`.

SSH binds to phone 127.0.0.1 only; ADB carries the traffic over USB. Android USB-debugging authorization must be accepted manually. Start the phone helper again after a reboot. This provides a terminal, not screen mirroring.