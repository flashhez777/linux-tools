# FLASH VAIN Viewer for Kali Linux

**FLASH VAIN Viewer** is an independent, Linux-native hardware inventory and telemetry GUI. Its visual direction is inspired by the dark, compact presentation of VAIN Viewer; it is not the original VAIN product and is not affiliated with the VAIN website or its authors.

## Install

On Kali Linux or a compatible Debian-family distribution:

    curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-vain-viewer.sh | sudo bash

Launch it from the desktop application menu, the **FLASH VAIN Viewer.desktop** shortcut created on the installing user's Desktop, or run:

    flash-vain-viewer

The installer installs the Python/Tk GUI, SMBIOS/PCI/sensor/SPD utilities, and a narrow privileged helper. It installs the current split PolicyKit packages `polkitd` and `pkexec` and verifies that the `pkexec` executable is present. It does not request the obsolete transitional PolicyKit package. It does not configure an application service, desktop autostart entry or boot parameter. It does configure the standard MSR module to load at boot where available.

## Hardware coverage

The application does not gate inventory by CPU generation. It uses Linux-provided interfaces and best-effort decoders, so it can identify hardware on supported Intel and AMD systems and other Linux CPU architectures where the relevant kernel interfaces exist.

| Area | Data source | Coverage and limitation |
|---|---|---|
| CPU identity and features | /proc/cpuinfo, lscpu | Vendor, model, family/model/stepping, flags, topology and microcode fields when exposed by the kernel |
| CPU frequency and cache | CPUFreq sysfs and CPU cache sysfs | Per-policy driver/governor/frequency limits and cache geometry where the kernel exports them |
| RAM capacity and DIMM inventory | SMBIOS Type 16/17 via dmidecode | Slot, capacity, DDR generation, manufacturer, part number, configured speed and voltage when firmware reports them |
| SPD data | decode-dimms from i2c-tools | SPD fields and JEDEC timing tables when a supported I2C/SMBus adapter and kernel EEPROM driver expose the DIMM |
| Memory-controller error telemetry | EDAC sysfs | Channel/DIMM labels and corrected/uncorrected error counters when a matching EDAC driver exists |
| Sensors | lm-sensors and /sys/class/hwmon | Temperature, voltage, fan, current and power readings exposed by the loaded hardware-monitoring drivers |
| PCI and USB | lspci, lsusb | Device IDs, bound kernel drivers and bus inventory |
| GPU telemetry | nvidia-smi, DRM sysfs and hwmon | NVIDIA temperature/utilization/VRAM/clocks/power/fan where supported; Intel/AMD kernel-exported busy, VRAM and sensor data. Read-only; no clocks, voltage, fan curves or power limits are changed. |
| Network adapters | sysfs and ethtool | Link state, driver/version, speed/duplex, RSS queue counts, ring sizes, coalescing, pause parameters, EEE and offload states. Read-only; MAC/IP addresses are omitted. |
| Firmware and platform | SMBIOS and ACPI table names | BIOS, board, processor inventory and available ACPI table names |
| CPU/kernel security state | Linux CPU vulnerability sysfs | Kernel-provided mitigation status |
| Optional MSR telemetry | msr-tools and the Linux msr module | A small vendor-gated allow-list of read-only status/counter registers on Intel and AMD Family 17h–1Ah where implemented |
| Full hardware tree | `lshw -json -sanitize -notime -quiet`, run by the root helper | Sanitized CPU, board, bus, storage, display, network, USB and other device inventory where lshw and the kernel expose it; the sanitizer removes IP addresses and serial numbers |

## GPU and network inspection

The GUI has dedicated **GPU** and **Network** pages.

The GPU page combines a serial-free nvidia-smi query with Linux DRM/hwmon attributes. It reports only properties exposed by the vendor driver and kernel. The Viewer does not change GPU clocks, voltage, fan curves, power limits, driver profiles, display modes or PCI configuration.

The Network page reads the adapter's sysfs link state and queue counts and, when ethtool is installed, queries driver information, offload features, channel counts, RX/TX ring sizes, interrupt coalescing, pause parameters and Energy Efficient Ethernet state. These are inspection values, not universal recommended values: the same toggle can trade CPU load, throughput, packet batching and latency differently across drivers and workloads. The Viewer therefore does not automatically disable offloads, alter RSS, resize rings or reset a network link.

The report intentionally omits MAC and IP addresses. Unsupported values are reported as unavailable rather than guessed.

## Per-user Process Governor

The GUI includes a **Governor** page that reads the current user's process and thread state from procfs. It displays CPU placement, allowed CPU lists, normal scheduler priority/nice, thread count, process I/O byte counters and the kernel OOM score/adjustment. It does not collect command-line arguments or inspect other users' processes.

The page can add, replace and remove exact-executable-name CPU profile rules. Rules are stored in the user's configuration directory at XDG_CONFIG_HOME/flash-performance-tuner/process-rules.json (normally ~/.config/flash-performance-tuner/process-rules.json) with mode 0600. The viewer validates the file before saving. Saving a rule does not itself write scheduler settings; the separate Process Director CLI/service must be installed to apply it.

```bash
# Install/enable the CPU and Process Director services from the current desktop user
curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-performance-tuner-install.sh -o /tmp/flash-performance-tuner-install.sh
sudo bash /tmp/flash-performance-tuner-install.sh

# Inspect the per-user rule file and service
flash-process-director status
systemctl --user status flash-process-director.service
```

Supported profiles are responsive, performance, throughput, balanced, background and efficiency. The director only manages processes owned by the logged-in user and uses normal Linux scheduler priority/affinity controls. It records per-thread before/after state and restores only values that still match its own last write. Another program's subsequent changes take precedence. I/O counters and OOM score are shown as telemetry; the viewer does not change I/O priority, cgroup weights or OOM adjustments.

## Memory timing accuracy

The viewer deliberately separates three different kinds of data:

1. **SMBIOS inventory** is firmware-provided information about the installed DIMMs and configured memory speed. Firmware may omit or misreport fields.
2. **SPD data** describes what the DIMM EEPROM advertises, including supported timing tables. SPD timing values are not proof that the memory controller is currently using those timings.
3. **Live memory-controller timings** are implementation-specific registers. There is no single portable Linux interface that exposes every primary, secondary and tertiary timing, PMIC value, termination value and per-DIMM setting across all DDR3/DDR4/DDR5 platforms.

This build reports live controller fields only when an existing kernel interface exposes them. It does not guess values, infer live timings from SPD profiles, or claim universal support for every memory controller. On some boards, detailed live timings are unavailable even as root.

## Kernel module loading

On supported x86 systems, the installer configures the standard in-tree Linux `msr` module in `/etc/modules-load.d/flash-vain-viewer.conf` and attempts to load it immediately. This enables the existing Linux MSR character-device interface for the current and subsequent boots when the running kernel provides the module. The Viewer still reads only its small, vendor-gated telemetry allow-list through the privileged helper.

Hardware-specific PCI, I2C/SMBus, EDAC and hwmon drivers remain under normal Linux device matching and driver binding. The installer does not force-load every driver or run broad hardware probing. Unsupported devices remain unavailable rather than being accessed through guessed register offsets.

This project does not embed an unrestricted generic Ring-0 interface or copy the complete source of Windows-only PawnIO, WinRing0, InpOutx64 or WinIO drivers. Their interfaces target Windows, their licensing terms differ, and a blind port would bypass Linux's device-driver ownership and safety checks. Linux-native drivers and documented kernel interfaces are used instead.

## Administrator / kernel access

The main GUI runs as the desktop user. The standard MSR module is configured for boot-time loading on supported x86 systems; the GUI requests polkit authentication only for the selected privileged probes:

- **Deep Probe (Root):** reads SMBIOS, a sanitized `lshw` hardware tree and a limited vendor-gated MSR list.
- **Read SPD:** runs decode-dimms to read SPD information exposed through Linux I2C/EEPROM drivers.
- **Load MSR:** retries loading the standard in-tree msr kernel module in the current session. The installer configures automatic boot loading on supported x86 systems.

The privileged helper accepts only three fixed actions: inventory, spd and enable-msr. The inventory action runs `lshw` with its JSON and sanitization options; it does not accept a user-supplied command or hardware address. It does not accept an arbitrary executable, file path, register address, PCI offset or memory address.

The viewer does **not** implement arbitrary MSR writes, PCI configuration writes, raw port I/O, /dev/mem, kernel-memory patching, ACPI modification, firmware flashing, voltage changes, overclocking or automatic sensors-detect probing. It does not disable Secure Boot, driver signing, kernel lockdown, IOMMU or other platform security controls.

If pkexec has no desktop authentication agent, the privileged features may be unavailable in that desktop session. The basic /proc, /sys, PCI and sensor pages can still work without administrator access.

## Tests

From the repository root:

    python3 -m unittest discover -s tests -p 'test_flash_vain_viewer.py' -v

The parser tests use synthetic CPU, SMBIOS and memory examples; they do not claim to validate every motherboard's firmware or sensor wiring.

## Files

- flash_vain_viewer.py — Tkinter GUI and read-only data collection
- flash_vain_viewer_core.py — CPU/SMBIOS/SPD parsing and formatting
- flash_vain_viewer_root.py — fixed-action privileged helper
- install-flash-vain-viewer.sh — Kali/Debian installer
- tests/test_flash_vain_viewer.py — parser regression tests
