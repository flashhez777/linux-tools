# FLASH NetHunter Rootless SSH Bridge (Legacy)

A live Kali NetHunter terminal on a Linux PC over USB. This release uses the Termux OpenSSH server with Ed25519 public-key authentication. It does not depend on the Kali `kali` account password that caused mobile authentication failures.

## 1. Install on the PC

Connect the phone by USB, enable Android Developer options and USB debugging, unlock the phone, and accept the RSA authorization prompt. Then run on Kali/Linux:

```bash
curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-nethunter-rootless-ssh-legacy.sh | bash
```

The installer installs ADB/OpenSSH client dependencies if needed, creates a dedicated Ed25519 key pair, copies the public key to Android Downloads through ADB, and installs the `nethunter-connect` CLI.

## 2. Run the one-time phone setup

Open the **Termux app** (not the Kali `nh` shell) and run:

```bash
curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-nethunter-phone-ssh.sh | bash
```

Approve Termux's shared-storage permission prompt if Android displays it. The helper installs Termux OpenSSH, authorizes the PC key, and starts an SSH server on phone localhost only.

## 3. Connect

Back on the PC:

```bash
nethunter-connect
```

The CLI verifies the key, opens the ADB USB forward, and starts `nh -r` in an interactive terminal. No SSH password is needed.

Other commands:

```bash
nethunter-connect status
nethunter-connect stop
```

## Security and limitations

- SSH binds only to `127.0.0.1:8022` inside Termux; ADB forwards it to PC `127.0.0.1:22222`.
- SSH password and keyboard-interactive authentication are disabled. The PC's Ed25519 key is required.
- The private key remains on the PC in `~/.ssh/flash-nethunter-bridge_ed25519`; only its public key is copied to the phone.
- Android USB-debugging authorization and Termux storage permission must be approved by the phone owner. These OS prompts cannot be bypassed by a script.
- Run the phone setup helper again after a phone reboot or if the bridge SSH service stops.
- This provides a terminal, not screen mirroring. The design targets Termux-based NetHunter Rootless. It does not configure a separate rooted NetHunter chroot service.
