# FLASH Elliot Desktop Widgets — Windows 10

A native, minimal Windows desktop HUD. It is a separate Windows implementation; it does not replace or modify the Linux Conky widgets.

## Design

One compact, fixed-size panel with three useful sections:

1. **System:** total CPU utilization, physical RAM usage and uptime.
2. **Network:** receive/transmit throughput on the most active Ethernet or Wi-Fi interface.
3. **Processes:** five processes with the strongest combined CPU and working-set memory footprint.

The design uses a dark slate surface, restrained teal/blue accents, readable Segoe UI text and compact monospace labels. The panel has small Pin, Pause, Minimize and Close controls. It starts unpinned so it does not cover applications or games. Pin is an explicit user action.

## Performance policy

| Component | Behavior |
|---|---|
| Windows | One WPF window |
| System / network refresh | Every 5 seconds |
| Process ranking | Every 30 seconds |
| Process count shown | Five |
| CPU sampling | Native GetSystemTimes API |
| Memory sampling | Native GlobalMemoryStatusEx API |
| Uptime | Native GetTickCount64 API |
| Network sampling | Cached .NET Ethernet/Wi-Fi interfaces |
| Process sampling | .NET Process objects, 30-second interval |
| External dependencies | None |
| Privileges | Standard user |
| Background services | None |
| Automatic startup | Not installed |

The HUD does not run Get-Counter, WMI/CIM polling, PowerShell subprocesses, packet capture, remote queries or continuous process enumeration. Process ranking is deliberately slower than the system/network display refresh.

A monitor cannot have literally zero overhead: it must sample counters and draw a window. This design limits the work and avoids unnecessary services and rapid polling.

## Deliberately omitted

- **CPU/GPU temperature:** Windows 10 does not expose a reliable, vendor-neutral CPU temperature value through a standard API on all systems. This HUD does not substitute ACPI zone readings or invent a number.
- **GPU utilization and VRAM:** omitted rather than launching vendor utilities or polling WMI.
- **Disk inventory, security events, developer tool inventory and market data:** not useful for this compact always-visible panel.
- **Packet capture and connection inspection:** omitted completely.
- **Automatic gaming/performance tweaks:** this is a read-only monitor, not a scheduler, service or registry tuner.

## Requirements

- Windows 10 (build 10240 or later) or Windows 11.
- Windows PowerShell 5.1.
- WPF / .NET Framework components included with Windows.
- No administrator rights and no third-party runtime or package.

## Install

Extract this folder, open Windows PowerShell 5.1 in the folder, and run:

    powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Install.ps1

The installer copies the app under %LOCALAPPDATA%\Programs\FLASH Elliot HUD and creates a Desktop and Start Menu shortcut. To install and open it immediately, add -Launch:

    powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Install.ps1 -Launch

The -ExecutionPolicy Bypass parameter applies only to that PowerShell process. The installer does not change the machine or user execution policy.

## Use

Open **FLASH Elliot HUD** from the Desktop or Start Menu. Use:

- **PIN** to keep the panel above other windows.
- **PAUSE** to stop sampling; **RESUME** restarts it.
- **—** to minimize it to the taskbar.
- **×** to close the process.

The window can be dragged by its header. The app is single-instance. No automatic startup entry is created.

## Uninstall

Run %LOCALAPPDATA%\Programs\FLASH Elliot HUD\Uninstall.ps1 from Windows PowerShell, or run the copied script directly. It removes only the application folder and the two shortcuts it created.

No services, drivers, scheduled tasks, registry entries, startup entries or global Windows settings are created or removed.
