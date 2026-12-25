# FLASH Ventoy installer

`install-flash-ventoy-kali.sh` installs the official Ventoy Linux application and creates a launcher on the desktop and in the Applications menu.

## Install

Run this from your Kali desktop session. If your terminal starts as root through the FLASH root-default terminal, the installer detects `SUDO_UID` / `SUDO_USER` and re-runs as the originating desktop account so the shortcuts are created in the correct home directory. A direct root login with no identifiable desktop user is refused. You can also open a normal-user shell with `flash-root-terminal user-shell`.

```bash
curl -fsSL --retry 3 --proto '=https' --tlsv1.2 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-ventoy-kali.sh \
  -o /tmp/install-flash-ventoy-kali.sh && \
bash /tmp/install-flash-ventoy-kali.sh install
```

The installer:
1. Checks that the system is Kali or Debian-family and installs missing download tools through APT only when required.
2. Reads the latest stable Ventoy release and Linux archive URL from the official Ventoy GitHub API.
3. Extracts the archive's published SHA-256 digest and verifies the downloaded archive before extraction.
4. Checks archive paths, links, file types and required architecture-specific GUI files before extraction.
5. Installs the verified release under `/opt/flash-ventoy/releases/` and switches `/opt/flash-ventoy/current` to it.
6. Retains previous FLASH-managed Ventoy releases during updates; unrelated existing `/opt` paths are not overwritten.
7. Creates `~/Desktop/Ventoy.desktop` (or the configured XDG Desktop folder), `~/.local/share/applications/flash-ventoy.desktop`, and `~/.local/bin/flash-ventoy-gui`.

The launcher opens Ventoy's native Linux GUI with the normal sudo authentication flow. It preserves the graphical session environment so the GUI can connect to the active X11 or Wayland desktop.

## Commands

```bash
bash /tmp/install-flash-ventoy-kali.sh status
bash /tmp/install-flash-ventoy-kali.sh install
```

Running `install` again checks upstream for the latest stable version and updates the active release. Previous FLASH-managed release directories are retained under `/opt/flash-ventoy/releases/`.

## USB safety

This installer installs only the Ventoy application on the Linux operating system. It does **not** choose a disk or run `Ventoy2Disk.sh` against a device. To create a Ventoy USB, open the desktop shortcut, select the intended USB drive in Ventoy, and confirm the operation there. Installing Ventoy to a USB drive erases that drive's existing partition layout and data.

## Upstream references

- [Ventoy releases](https://github.com/ventoy/Ventoy/releases)
- [Ventoy Linux GUI documentation](https://www.ventoy.net/en/doc_linux_gui.html)
- [Ventoy Linux installation commands](https://www.ventoy.net/en/doc_start.html)
