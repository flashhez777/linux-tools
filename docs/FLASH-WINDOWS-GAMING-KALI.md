# FLASH Windows Gaming Compatibility for Kali Linux

**Version:** 1.2.0  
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


## Windows 11-inspired desktop UI

The separate flash-windows-gaming-kali-ui.py application provides a Windows 11-inspired control center: left navigation, dashboard cards, game picker, Wine prefix selector, per-launch GameMode/MangoHud/Gamescope controls, engine catalogue, controller inventory, DirectX diagnostics and update controls. It is a Linux desktop application and does not replace the Kali shell, Explorer, DWM, Windows registry or Windows services.

Launch it with flash-windows-gaming-kali-ui, or use the desktop/menu shortcut created by the installer. Tkinter is supplied by python3-tk when available.

## Game-engine compatibility catalogue

The UI and CLI expose engine profiles for Unreal, Unity, Godot, CRYENGINE, Source, Source 2, id Tech, GameMaker, RPG Maker, Ren'Py, Frostbite, Creation Engine, MonoGame/XNA, Electron/Chromium and custom engines. The profiles describe common graphics API routes: Direct3D 9/10/11 through DXVK, Direct3D 12 through VKD3D-Proton, and native Vulkan/OpenGL paths.

An engine name does not prove compatibility. Each game depends on its actual renderer, build, launcher, DRM, codecs, anti-cheat, GPU features and Wine/Proton version. The engine selector is guidance and does not patch the engine or force a renderer.

## DirectX 12 Agility SDK

As checked on December 24, 2026, Microsoft's latest retail Agility SDK is 1.621.0, with D3D12SDKVersion = 621. The latest listed preview is 1.722.1-preview. Retail 1.621.0 was released on December 2, 2026. See the official DirectX Agility SDK downloads page:
https://devblogs.microsoft.com/directx/directx12agility/

Microsoft describes the application-local runtime model here:
https://devblogs.microsoft.com/directx/gettingstarted-dx12agility/

Agility SDK is an app-local Windows D3D12 redistributable. A participating game's executable exports D3D12SDKVersion and D3D12SDKPath; the Windows D3D12 loader selects the app-local D3D12Core.dll and checks the requested SDK version. It is not a Linux graphics driver and must not be copied indiscriminately into Wine prefixes.

FLASH exposes these commands:

    flash-windows-gaming-kali agility
    flash-windows-gaming-kali agility --game "/path/to/game.exe"
    flash-windows-gaming-kali agility --download-sdk

The NuGet download is stored in FLASH's private per-user data directory. It is a developer reference package only; FLASH does not inject Microsoft's Windows D3D12Core runtime into Wine. VKD3D-Proton implements its own D3D12-to-Vulkan path, including a D3D12Core loader split for games that expect that file layout, but this does not equal full Agility SDK 1.621 feature support. Do not claim Shader Model 6.10, new depth UAV features or preview DXR features work unless the specific VKD3D-Proton version, GPU driver and game support them.

## Automatic updates

The installer enables a weekly systemd user timer by default. It checks GitHub's main branch, resolves the latest commit to an immutable SHA, downloads only the FLASH core and UI from that commit over HTTPS, verifies their identity markers and Python syntax, saves the previous files, then atomically replaces them. If a replacement fails, already replaced files are restored from the in-memory originals. The updater does not run as root.

    flash-windows-gaming-kali update
    flash-windows-gaming-kali update --apply
    systemctl --user status flash-windows-gaming-kali-update.timer
    systemctl --user list-timers flash-windows-gaming-kali-update.timer

The scheduled updater updates FLASH itself, not the operating system. Kali APT owns Wine/Mesa and system packages; Steam owns its Proton runtimes; game launchers own their app metadata. FLASH does not silently replace game prefixes or download opaque graphics DLLs. Wine/Proton graphics components use their own supported package/launcher channels. Update backups are stored below ~/.local/share/flash-windows-gaming-kali/backups/.

Disable automatic updates during install with --no-auto-update. Uninstall removes only the FLASH-marked timer/service and preserves Wine prefixes and games by default.


## Steam Proton runner

The desktop UI and CLI can launch a Windows executable through an already-installed Steam Proton runtime. Proton is discovered in the normal Steam library, the Steam Flatpak library, and Steam's compatibilitytools.d directories. Steam must be installed and opened at least once, and a Proton compatibility tool must already be installed in Steam.

For the CLI:

    flash-windows-gaming-kali run --proton --prefix game-a --performance --mangohud -- /absolute/path/game.exe

The UI has a runner selector for Wine or Steam Proton. Proton uses an isolated compatdata directory under that FLASH prefix and lets Proton create its own pfx on first launch. Proton supplies VKD3D-Proton for Direct3D 12 and DXVK for supported Direct3D 9/10/11 games. Steam remains the owner of the Proton runtime updates; the FLASH updater does not replace Steam's Proton builds.



## Anti-cheat preflight and compatibility

FLASH adds a read-only anti-cheat preflight page and CLI. It scans a bounded number of game-directory file names (no more than 12,000 entries and six directory levels), does not read process memory or raw game data, and never disables or modifies protection components.

Run:

    flash-windows-gaming-kali anticheat "/path/to/game"
    flash-windows-gaming-kali --json anticheat "/path/to/game"

Or open the desktop UI and select **Anti-cheat**. Choose the game directory (or transfer the selected executable from the Games page), then run **Scan anti-cheat markers**.

Recognized filename families include Easy Anti-Cheat, BattlEye, Riot Vanguard, FACEIT Anti-Cheat, RICOCHET, EA Javelin, XIGNCODE, nProtect GameGuard, ACE Anti-Cheat and PunkBuster. This is a filename heuristic, not a full anti-cheat detector or a live attestation. A missing marker does not mean that a game is compatible or has no anti-cheat; a detected marker does not prove that the game is currently loading it.

### What the compatibility result means

- **Easy Anti-Cheat and BattlEye:** Proton support exists, but the game publisher must enable the Linux/Proton integration for the exact title. The presence of EAC or BattlEye files alone does not confirm that the publisher enabled it. Valve's Steamworks documentation describes the required game-specific steps: https://partner.steamgames.com/doc/steamhardware/proton
- **Windows kernel-driver protection:** Wine/Proton cannot load Windows .sys drivers. For a title that requires such a driver, use a supported native Windows installation; dual boot is the most direct option.
- **Other or unverified protections:** consult the publisher's current support page for the exact game, build, and anti-cheat configuration. Do not assume Proton support from the anti-cheat vendor name alone.
- **Virtual machines:** a Windows VM can still be rejected by an anti-cheat or publisher policy. GPU passthrough does not guarantee acceptance. FLASH does not hide virtualization, spoof hardware, forge attestation, disable Secure Boot checks, or bypass anti-cheat.

No general-purpose Wine/Proton patch can guarantee compatibility with all anti-cheat products. Anti-cheat support is a publisher-controlled, title-specific decision. This tool provides an honest preflight and a launch-path recommendation; it does not circumvent enforcement.

The installer logs this boundary as an informational message. It is not an installation failure.


## // Startup recovery, compatibility and performance pages

The desktop UI opens its Home page before collecting hardware and runtime details. Optional USB, Bluetooth and SDL probes are time-bounded and a failed probe is treated as unavailable metadata rather than a fatal application error. If the GUI still fails to start, its traceback is appended to:

    ~/.local/state/flash-windows-gaming-kali/ui-startup.log

The desktop entry uses the same launcher wrapper and can send a desktop notification when a startup error occurs. On installations using a custom `XDG_STATE_HOME`, the log is stored below that state directory.

The **Compatibility** page checks local Wine/Winetricks/Steam/Proton availability, Vulkan and OpenGL diagnostics, GameMode, MangoHud, Gamescope, SDL diagnostics and foreign package architectures. These are local environment checks, not per-game certification. The exact game's launcher, DRM, API, driver and publisher anti-cheat policy still determine compatibility.

The **Performance** page reports read-only CPU utilization/frequency, CPU governors exported by cpufreq, memory/swap use, load average, and GPU telemetry exported by DRM sysfs or `nvidia-smi`. It can refresh every three seconds while open. It does not change CPU/GPU clocks, voltage, fan curves, power limits, kernel parameters or scheduler policy.

Useful recovery commands:

    flash-windows-gaming-kali-ui
    tail -n 100 ~/.local/state/flash-windows-gaming-kali/ui-startup.log
    python3 -c 'import tkinter; print("Tkinter OK")'
    echo "${DISPLAY:-${WAYLAND_DISPLAY:-no graphical display variable}}"

If Tkinter is missing on Kali, install the distribution package:

    sudo apt update && sudo apt install -y python3-tk


## Proton-first Windows executable support

The installer provisions the common 64-bit and 32-bit Wine/Proton host dependencies available in the configured Kali repositories: Vulkan loader and Mesa ICDs, OpenGL, X11/Wayland, SDL, audio backends, HID, GameMode, MangoHud, Gamescope, Protontricks and UMU Launcher (when packaged by the configured repositories). If NVIDIA's proprietary driver utility is present, it also requests the matching i386 NVIDIA driver/Vulkan user-space packages when APT exposes them. Missing optional package candidates are reported and skipped rather than guessed or downloaded from unknown sources.

**Proton is installed and updated by the Steam client**, not copied into a FLASH Wine prefix. After the APT installation, FLASH asks Steam to install Proton Experimental (Steam tool App 1493710). Steam may need to finish its first-run update and the user may need to sign in and approve/finish the download. Steam also obtains the Steam Linux Runtime components required by the Proton build. Valve's Proton project recommends using the Proton versions supplied by Steam: https://github.com/ValveSoftware/Proton and Steam Runtime documentation: https://github.com/ValveSoftware/steam-runtime.

FLASH searches both the main Steam library and secondary libraries listed in `steamapps/libraryfolders.vdf`. When Proton is installed, the control center defaults to **Steam Proton** and the CLI `run` command also prefers Proton. Use `--wine` to explicitly select Wine for a title that behaves better with it.

When `umu-run` is installed, FLASH uses it for standalone Proton launches. UMU provides the Steam Linux Runtime container and Proton environment outside Steam, and can manage/download its runtime components; FLASH supplies the selected Steam Proton build through `PROTONPATH`. If UMU is unavailable, FLASH uses the selected Proton executable directly.

The installer registers a per-user default handler for Windows `.exe` files. Double-clicking an `.exe` uses the FLASH handler and the Proton runtime, with a managed shared prefix named `exe-default`. If Proton is not installed yet, the handler opens Steam's Proton Experimental install page; finish the Steam setup/download and open the `.exe` again. The handler is user-scoped and does not change other users' defaults. Uninstall restores the previous MIME defaults when they were recorded.

Useful commands:

    flash-windows-gaming-kali open-exe "/path/to/setup.exe"
    flash-windows-gaming-kali run "/path/to/game.exe"          # Proton when installed
    flash-windows-gaming-kali run --wine "/path/to/game.exe"   # force Wine
    flash-windows-gaming-kali status

In Steam, open **Settings → Compatibility** and enable Steam Play for other titles to make Proton available by default for non-whitelisted Windows titles in your Steam library. FLASH's direct `.exe` association does not depend on that Steam-library setting.

This is still a user-mode compatibility stack, not native Windows. It cannot load Windows kernel drivers, reproduce every Windows API, or guarantee every game, DRM, anti-cheat, peripheral driver, codec, or installer will work. Steam login and runtime downloads remain governed by Steam. Do not treat Proton as a replacement for a Windows installation where a title specifically requires Windows kernel-mode components.
