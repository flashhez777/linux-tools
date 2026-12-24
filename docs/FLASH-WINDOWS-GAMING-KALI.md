# FLASH Windows Gaming Compatibility for Kali Linux

**Version:** 1.0.0  
**Installer:** `install-flash-windows-gaming-kali.sh`  
**CLI and diagnostics:** `flash-windows-gaming-kali.py`

FLASH builds a Linux-native compatibility stack for running supported Windows games on Kali. It is not a Windows 11 virtual machine and does not emulate the Windows NT kernel.

## Install

Run this from the logged-in desktop account, without `sudo` in front of the installer:

```bash
curl -fsSL --retry 3 --proto '=https' --tlsv1.2 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-windows-gaming-kali.sh \
  -o /tmp/install-flash-windows-gaming-kali.sh && \
bash -n /tmp/install-flash-windows-gaming-kali.sh && \
bash /tmp/install-flash-windows-gaming-kali.sh
```

The installer checks Kali/Debian-family identity and x86_64 architecture, refreshes configured APT metadata, enables Debian's `i386` package architecture unless `--no-i386` is supplied, then installs available Wine, Winetricks, Vulkan/Mesa, SDL/HID, controller-diagnostic and performance packages. It installs Steam and Lutris only when matching packages are available from the system's already-configured APT repositories. It does not add third-party APT repositories or download opaque driver binaries.

APT actions and enabling `i386` require an administrator password. The installer itself, Wine prefix and game processes run as the normal desktop user. It never runs Wine or a game as root. The default 64-bit Wine prefix is created under:

```text
~/.local/share/flash-windows-gaming-kali/prefixes/default
```

The installer attempts to initialize this prefix and configure DXVK and VKD3D using Winetricks. A failed optional graphics-component download is reported without deleting or corrupting the initialized prefix.

Options:

```bash
# Skip 32-bit dependencies and do not enable i386
bash install-flash-windows-gaming-kali.sh --no-i386

# Remove the FLASH launcher and application only; retain installed packages and all game data
bash install-flash-windows-gaming-kali.sh --uninstall

# Explicitly remove FLASH-managed Wine prefixes and games as well
bash install-flash-windows-gaming-kali.sh --uninstall --purge-prefix
```

Uninstall does not remove shared Wine/Steam packages or disable the system-wide `i386` architecture. Those may be used by other applications. The default uninstall preserves prefixes and game files.

## What the compatibility stack does

| Component | Role |
|---|---|
| Wine | Implements Windows user-mode APIs on Linux. |
| Steam + Proton (when Steam is available/installed) | Valve's game-focused Wine-based compatibility runtime, selected per game in Steam. Proton itself is installed and updated by Steam. |
| DXVK | Translates Direct3D 9/10/11 to Vulkan for the managed Wine prefix. |
| VKD3D | Provides the Direct3D 12-to-Vulkan path where the selected Wine/Proton build and game support it. |
| Vulkan + Mesa | Supplies the native Linux graphics API and open graphics drivers for supported hardware. |
| GameMode | Optional per-launch performance coordination. |
| MangoHud | Optional per-launch FPS, frame-time and hardware overlay. |
| Gamescope | Optional per-launch game compositor/session wrapper. |
| SDL2 / HIDAPI / evdev / joystick | Input discovery and normalized controller support across games and launchers. |
| `steam-devices` udev rules | Device permissions and identification for supported Steam hardware. |

This setup uses the host's actual Linux GPU driver. It does not create a virtual NVIDIA/AMD/Intel device, spoof a PCI ID, combine iGPU/dGPU hardware, or install a Windows display driver.

## Controllers, HID and peripherals

The installer adds available packages for SDL2, HIDAPI, `steam-devices`, `evtest`, `joystick`, `usbutils`, BlueZ and Python evdev support. The Linux kernel and udev remain responsible for binding actual device drivers and exposing input nodes. SDL maps supported physical controllers to a consistent gamepad layout; Steam Input can add per-game remapping when the game runs through Steam.

The intended coverage includes:

- **USB HID:** gamepads, keyboards, mice, numeric/key pads, joysticks, many racing wheels, HOTAS and other standard HID devices supported by the host kernel.
- **Bluetooth HID:** supported controllers and peripherals paired through BlueZ. Bluetooth is not forcibly enabled or reconfigured by the installer.
- **Xbox-style controllers:** kernel `xpad` where supported, with SDL/Steam Input mapping on top.
- **PlayStation controllers:** kernel `hid-playstation` and SDL/Steam Input where supported; exact touchpad, gyro, adaptive-trigger and haptics features depend on the controller, kernel and application.
- **Nintendo controllers:** kernel `hid-nintendo` and SDL/Steam Input where supported.
- **Generic/legacy devices:** evdev, `hidraw` and joystick interfaces where the kernel exposes them. Vendor-specific wheels, flight controls and specialist USB devices may require additional Linux drivers or per-game mappings.

Windows OEM configuration programs, vendor-only Windows drivers, proprietary firmware flashers and every device-specific feature are not automatically reproduced. A standard controller may work while a special OLED, macro, RGB, gyro, force-feedback or adaptive-trigger feature remains unavailable. Device support is determined by the actual Linux kernel, firmware, udev and userspace stack—not by the marketing label on a Windows 11 driver package.

FLASH deliberately does **not** add permissive global `/dev/input` or `/dev/hidraw` rules and does not add the user to the broad `input` group. That group can expose keyboard events from other users. It also does not install unreviewed DKMS/out-of-tree controller drivers or force-load random kernel modules.

### Controller and HID diagnostics

```bash
flash-windows-gaming-kali controllers
flash-windows-gaming-kali --json controllers
flash-windows-gaming-kali status
```

The report lists device names, input-node aliases, available HID raw nodes, relevant loaded kernel modules and—when present—USB, Bluetooth and SDL device listings. It is metadata-only: it does not record keyboard input, button presses, raw HID reports, device serials or game activity. For an interactive controller test, use Steam's controller test page or a trusted local SDL/joystick test utility. `evtest` can read sensitive keyboard events; use it only on a device you intentionally selected, and do not pipe its output into public logs.

## Create a prefix and run a game

Initialize the default prefix (the installer attempts this automatically):

```bash
flash-windows-gaming-kali init
```

Use a separate prefix for a game or launcher that needs a distinct dependency set:

```bash
flash-windows-gaming-kali init --prefix game-a
```

Launch a Windows executable. Keep the executable path quoted when it contains spaces:

```bash
flash-windows-gaming-kali run --prefix game-a --performance --mangohud -- \
  "$HOME/Games/Game A/game.exe" -fullscreen
```

Optional launch switches:

- `--performance` uses `gamemoderun` when GameMode is installed.
- `--mangohud` enables the MangoHud overlay.
- `--fps-limit 60` requests a MangoHud frame-rate cap (valid range: 15–360; zero means no cap).
- `--gamescope` wraps the process in Gamescope.
- `--prefix NAME` chooses a separate managed Wine prefix.
- `--dry-run` prints the exact command and selected environment without launching it.

The launch path uses an argument vector rather than a shell command string. FLASH sets per-process Wine/DXVK/VKD3D logging to quiet levels and a Mesa shader-cache size hint. It does not globally change CPU governors, GPU clocks, voltage, fan curves, kernel parameters, swap, or power-manager settings. Hardware thermal and firmware limits remain in force. Performance switches are opt-in per launch because GameMode, overlays and compositors can change frame pacing or compatibility on some systems.

## Steam and Proton

If `steam-installer` is available in configured Kali repositories, the installer installs it. Steam's Proton runtime is downloaded and maintained by Steam; select a game's compatibility tool in its Properties → Compatibility panel after enabling Steam Play in Steam settings. Lutris is also installed only when its package is available. If Steam is not available in the configured repositories, use an official distribution-supported Steam installation path; do not install random third-party repacks.

Steam/Proton is generally the preferred path for supported games. Use the FLASH-managed Wine prefix for games launched outside Steam. Do not copy Proton files into system directories or reuse one prefix across unrelated launchers.

## Important compatibility limits

1. **No Windows NT kernel emulation.** Wine/Proton provide Windows user-mode API compatibility. They do not boot the Windows kernel or implement a general Windows kernel-driver environment. The presence of Wine's partial kernel-interface compatibility code does not make Windows `.sys` drivers loadable on Kali.
2. **No Windows kernel drivers.** Windows-only GPU, RGB, anti-cheat, controller, audio, storage and monitoring drivers are not installed or loaded. Linux-native drivers must support the hardware.
3. **Anti-cheat is per title.** Some games using Easy Anti-Cheat or BattlEye can support Proton only when the game publisher enables/configures the Linux/Proton support path. Kernel-mode anti-cheat and kernel-space DRM are not generally supported under Proton. Check the game publisher and Valve's current Proton documentation before buying or troubleshooting a multiplayer title.
4. **No universal Windows 11 parity.** DirectX translation, launchers, DRM, video codecs, vendor utilities and hardware features vary by game, GPU driver, firmware and kernel release. Consult game-specific compatibility data.
5. **Architecture scope.** This release targets x86_64 Kali. It does not claim x86 Windows game support on ARM64.

For an actual Windows kernel and full Windows driver stack, use a properly licensed Windows installation in a supported VM (with compatible GPU/USB passthrough where available) or dual boot. That is a different solution with additional hardware, licensing, security and performance requirements.

## Validation and support information

The installer validates the downloaded Python helper with `py_compile` before installation. The repository test suite checks installer contracts, safe prefix-name validation, controller parsing, metadata-only reporting, per-process environment construction and safe launch preconditions. Package availability and actual game/device compatibility must still be validated on the target Kali hardware.
