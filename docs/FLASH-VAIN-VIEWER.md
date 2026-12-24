# FLASH VAIN Viewer for Kali Linux

**FLASH VAIN Viewer** is an independent, Linux-native hardware inventory and telemetry GUI. Its visual direction is inspired by the dark, compact presentation of VAIN Viewer; it is not the original VAIN product and is not affiliated with the VAIN website or its authors.

## Install

On Kali Linux or a compatible Debian-family distribution:

    curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-vain-viewer.sh | sudo bash

Launch it from the desktop application menu, the **FLASH VAIN Viewer.desktop** shortcut created on the installing user's Desktop, or run:

    flash-vain-viewer

The installer installs the Python/Tk GUI, SMBIOS/PCI/sensor/SPD utilities, and a narrow privileged helper. It installs the current split PolicyKit packages polkitd and pkexec and verifies that pkexec is present. It also detects and configures available standard kernel telemetry modules for boot loading: msr on x86, plus ee1004, spd5118, at24 and eeprom only when the running kernel provides them. Unsupported module names are omitted. No generic I2C userspace device or unrestricted hardware-access driver is installed.

## Hardware coverage

The application does not gate inventory by CPU generation. It uses Linux-provided interfaces and best-effort decoders, so it can identify hardware on supported Intel and AMD systems and other Linux CPU architectures where the relevant kernel interfaces exist.

| Area | Data source | Coverage and limitation |
|---|---|---|
| CPU identity and features | /proc/cpuinfo, lscpu | Vendor, model, family/model/stepping, flags, topology and microcode fields when exposed by the kernel |
| CPU frequency and cache | CPUFreq sysfs and CPU cache sysfs | Per-policy driver/governor/frequency limits and cache geometry where the kernel exports them |
| RAM capacity and DIMM inventory | SMBIOS Type 16/17 via dmidecode | Slot, capacity, DDR generation, manufacturer, part number, configured speed and voltage when firmware reports them |
| SPD data | decode-dimms, kernel EEPROM/NVMEM sysfs attributes, ee1004 and spd5118 | Automatically reads supported DDR3/DDR4/DDR5 SPD sources exposed by the kernel; raw device metadata and decoded timings are reported where the installed decoder supports them |
| Memory-controller error telemetry | EDAC sysfs | Channel/DIMM labels and corrected/uncorrected error counters when a matching EDAC driver exists |
| Sensors | lm-sensors and /sys/class/hwmon | Hierarchical chip/channel inventory with temperature, voltage, fan, current, power, energy, humidity, frequency and limit/alarm attributes where the driver exports them; standard units are normalized for display |
| PCI and USB | lspci, lsusb | Device IDs, bound kernel drivers and bus inventory |
| GPU telemetry | nvidia-smi, DRM sysfs and hwmon | NVIDIA VBIOS, PCI bus/link, VRAM, clocks, temperature/utilization/power/fan where supported; Intel/AMD kernel-exported identity, busy, VRAM, GT-frequency and sensor data. Read-only; no clocks, voltage, fan curves or power limits are changed. |
| Network adapters | sysfs and ethtool | Link state, driver/version, speed/duplex, RSS queue counts, ring sizes, coalescing, pause parameters, EEE and offload states. Read-only; MAC/IP addresses are omitted. |
| Firmware and platform | SMBIOS and ACPI table names | BIOS, board, processor inventory and available ACPI table names |
| CPU/kernel security state | Linux CPU vulnerability sysfs | Kernel-provided mitigation status |
| MSR telemetry | rdmsr and the Linux msr module | A vendor/family-gated allow-list of read-only status/counter registers; package values are read on CPU 0 and selected per-core counters are sampled across online logical CPUs |
| Full hardware tree | `lshw -json -sanitize -notime -quiet`, run by the root helper | Sanitized CPU, board, bus, storage, display, network, USB and other device inventory where lshw and the kernel expose it; the sanitizer removes IP addresses and serial numbers |

## CPU-Z / GPU-Z / HWiNFO-style hardware profiles

Version 0.6.0 adds a dedicated **HWiNFO** page and expands the **Hardware Profiles**, **CPU**, **GPU**, **Memory** and **Sensors** pages with Linux-native equivalents of several common system-information fields:

| Reference capability | Linux implementation | Limitation |
|---|---|---|
| CPU-Z CPU tab | Per-logical-CPU `/proc/cpuinfo` identity, microcode, frequency sample and instruction-feature matrix; kernel topology, cache and CPUFreq data | Linux does not expose every CPUID leaf or a universal manufacturing-process/TDP decoder |
| CPU-Z extended identification | `lscpu -J` and optional `cpuid -1` fixed probes | Availability depends on installed cpuid utility and CPU/kernel support |
| CPU-Z mainboard tab | SMBIOS BIOS, board, chipset and processor records through `dmidecode` | Firmware can omit or misreport fields |
| CPU-Z memory/SPD tab | SMBIOS DIMM inventory, kernel SPD/NVMEM interfaces and `decode-dimms` | Advertised SPD profiles are not necessarily live memory-controller timings |
| GPU-Z graphics-card tab | DRM identity, PCI subsystem IDs, driver binding and PCIe links; NVIDIA query includes VBIOS, bus ID, PCIe generation/width, VRAM total/used/free, clocks, fan, temperature, utilization and power where supported | Shader counts, TMUs/ROPs, board power limits, memory bus width and other board-specific fields remain vendor/driver-dependent |
| GPU-Z sensors | Existing NVIDIA/DRM/hwmon sensor paths | Telemetry depends on driver support and permissions |
| GPU-Z / HWiNFO graphics diagnostics | Bounded `glxinfo -B`, `vulkaninfo --summary` and `clinfo --list` output when installed | Only the active userspace graphics runtime is described; this does not prove every API capability or performance level |
| HWiNFO device tree | Sanitized `lshw`, PCI sysfs and kernel bus inventory | Device details are limited to what firmware and bound drivers publish |
| HWiNFO sensor hierarchy | `/sys/class/hwmon` chip/channel attributes and driver labels | Sensor names, wiring, scaling and availability depend on board design and the bound kernel driver; no universal mapping guarantees that a channel is CPU/GPU/VRM temperature |
| Storage health | Privileged `smartctl --scan-open` plus `smartctl -x` on validated /dev paths | Read-only health reports only; does not launch self-tests or change drive settings |
| HWiNFO audio inventory | ALSA `/proc/asound/cards` and `/proc/asound/pcm` | Does not open audio streams or measure latency |
| HWiNFO reporting | JSON, CSV, HTML and multi-section text export | Sensor history/alerts/OSD are separate monitoring features and are not claimed here |

The **EXPORT** action supports `.json`, `.csv`, `.html` and `.txt`. CSV is flattened into field/value records; HTML escapes hardware-provided text; unique serial, UUID, MAC/IP and asset-tag fields are redacted in flattened exports. The text report combines all detail pages in one file.\n\nThe CPU feature matrix reports the intersection and union of flags across logical CPUs. This is useful on hybrid systems: a flag that is present on only a subset of CPUs is shown as heterogeneous rather than silently treated as universally available. The per-CPU frequency values are instantaneous kernel-reported samples, not guaranteed sustained clocks.

PCIe link information comes from the kernel's PCI sysfs attributes. The collector does not read or write PCI configuration space. The graphics runtime commands are fixed, non-mutating queries and their outputs are bounded and filtered for UUID/serial/address identifiers. The Linux kernel documents PCI sysfs resources separately from ordinary read-only identity attributes; the Viewer deliberately reads only the latter. See the [PCI sysfs documentation](https://docs.kernel.org/PCI/sysfs-pci.html) and [sysfs ABI guidance](https://docs.kernel.org/admin-guide/sysfs-rules.html).

The installer adds optional diagnostic packages where available: `hwinfo`, `inxi`, `cpuid`, `mesa-utils`, `vulkan-tools`, `clinfo`, `smartmontools` and `nvme-cli`. Missing packages are reported without preventing the core GUI from being installed. The Viewer reports optional tool availability; it does not run SMART self-tests, stress tests, GPU render tests or benchmarks automatically.

This is feature-inspired independent Linux software. It does not contain HWiNFO, GPU-Z, CPU-Z or VAIN Viewer code, and it does not claim exact feature or sensor parity with proprietary Windows applications. Some Windows-only capabilities have no equivalent portable Linux driver interface.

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

## Automatic privileged hardware scan

The GUI first collects unprivileged /proc, /sys, PCI, GPU, network, sensor, CPU-probe and process telemetry. After that initial scan, it automatically starts one fixed privileged inventory action through PolicyKit. That action also requests expanded PCI capability and storage-health reads using fixed tools and validated block-device paths. The authentication prompt is provided by pkexec; the application does not store or request the administrator password itself.

That single helper action reads SMBIOS, the sanitized lshw device tree, SPD data and the approved MSR list, and collects the expanded read-only HWiNFO/GPU-Z/CPU-Z-class inventory. It uses `lspci -nnvv` for PCI capabilities and `smartctl -x` only for paths returned by `smartctl --scan-open` that match a bounded device-name allow-list. It loads only the named in-tree telemetry modules which are available for the running kernel. If authentication is cancelled or the desktop has no PolicyKit agent, the unprivileged inventory remains usable and the automatic privileged status is shown in the status bar. Read SPD and Deep Probe remain available as manual refresh actions.

The SPD helper loads ee1004 for supported DDR4 EEPROMs and spd5118 for supported DDR5 SPD hubs, plus at24/eeprom where those modules exist. It reads only EEPROM/NVMEM attributes exposed by bound kernel drivers and invokes decode-dimms. It does not run i2cdetect, use raw i2c-dev, force an I2C device onto a bus, or write SPD data. The Linux spd5118 driver documents both DDR5 temperature telemetry and an EEPROM binary attribute; the ee1004 driver is the kernel's DDR4 SPD EEPROM driver.

The MSR page reads selected per-logical-CPU counters on every online CPU using rdmsr's all-processor mode. The per-CPU set remains vendor/family gated. Package-level counters are still reported separately, and any register that the particular CPU does not implement is reported as unavailable.

## Memory timing accuracy

The viewer deliberately separates three different kinds of data:

1. **SMBIOS inventory** is firmware-provided information about the installed DIMMs and configured memory speed. Firmware may omit or misreport fields.
2. **SPD data** describes what the DIMM EEPROM advertises, including supported timing tables. SPD timing values are not proof that the memory controller is currently using those timings.
3. **Live memory-controller timings** are implementation-specific registers. There is no single portable Linux interface that exposes every primary, secondary and tertiary timing, PMIC value, termination value and per-DIMM setting across all DDR3/DDR4/DDR5 platforms.

This build reports live controller fields only when an existing kernel interface exposes them. It does not guess values, infer live timings from SPD profiles, or claim universal support for every memory controller. On some boards, detailed live timings are unavailable even as root.

## Kernel module loading

The installer checks which standard telemetry modules are available for the running kernel and writes only those names to `/etc/modules-load.d/flash-vain-viewer.conf`. On x86 this includes `msr` where present. For SPD it checks `ee1004` (DDR4), `spd5118` (DDR5 SPD hubs), and the generic `at24`/`eeprom` EEPROM drivers. It attempts to load those available modules immediately. If a module is not built or packaged for the installed kernel, it is omitted and its status is reported.

Hardware-specific PCI, I2C/SMBus, EDAC and hwmon drivers otherwise remain under normal Linux device matching and driver binding. The installer does not force-load arbitrary device drivers, run broad bus scans, or enable the raw `i2c-dev` interface. Unsupported devices remain unavailable rather than being accessed through guessed register offsets.

This project does not embed an unrestricted generic Ring-0 interface or copy the complete source of Windows-only PawnIO, WinRing0, InpOutx64 or WinIO drivers. Their interfaces target Windows, their licensing terms differ, and a blind port would bypass Linux's device-driver ownership and safety checks. Linux-native drivers and documented kernel interfaces are used instead. The implementation is based on publicly documented VAIN Viewer functionality rather than decompilation or copied executable code. The VAIN Viewer page describes per-DIMM primary, secondary and tertiary timings, PMIC/voltage/termination readings, and currently lists AMD Zen 4/5 and Intel LGA 1700/1851 as compatible. This Linux implementation does not claim that every one of those live memory-controller fields can be read on every board.

## Administrator / kernel access

The main GUI runs as the desktop user. Standard MSR and SPD EEPROM modules are configured for boot-time loading when available. After the initial unprivileged scan, the GUI requests PolicyKit authentication once for the combined privileged hardware inventory:

- **Automatic startup scan:** after the unprivileged inventory, requests PolicyKit approval once and reads SMBIOS, a sanitized lshw hardware tree, supported SPD EEPROMs and the vendor-gated MSR list.
- **Deep Probe (Root):** manually repeats the same full inventory.
- **Read SPD:** manually refreshes decoded SPD and kernel-exposed EEPROM metadata.
- **Load MSR:** retries loading the standard in-tree msr kernel module in the current session. The installer configures automatic boot loading on supported x86 systems.

The privileged helper accepts only three fixed actions: inventory, spd and enable-msr. The inventory action runs `lshw` with its JSON and sanitization options, plus fixed `lspci` and `smartctl` probes. Storage paths are matched against a strict device-node pattern before use. It does not accept a user-supplied command, arbitrary executable, file path, register address, PCI offset or memory address.

The viewer does **not** implement arbitrary MSR writes, PCI configuration writes, raw port I/O, /dev/mem, kernel-memory patching, ACPI modification, firmware flashing, voltage changes, overclocking or automatic sensors-detect probing. It does not disable Secure Boot, driver signing, kernel lockdown, IOMMU or other platform security controls.

If pkexec has no desktop authentication agent, the privileged features may be unavailable in that desktop session. The basic /proc, /sys, PCI and sensor pages can still work without administrator access.

## Safe Controls page (v0.8)

The Viewer now offers two bounded, administrator-approved write operations through the existing fixed-action PolicyKit helper:

- **CPUFreq policy:** choose a discovered policy, an advertised governor and optional minimum/maximum frequencies within that policy's hardware-reported range.
- **PCI runtime power:** choose a discovered PCI BDF and set its runtime-PM policy to `auto` or `on`.

No changes are applied automatically. Values are validated by the helper, and failed changes are reported; CPUFreq updates attempt to restore the original settings after a partial failure.

The page explicitly keeps these four generic operations disabled: arbitrary MSR writes, generic I/O-port access, arbitrary physical-memory mapping and raw PCI configuration writes. CPUFreq and runtime-PM settings are safer Linux-native alternatives, not register-level equivalents.

## FLASH Linux hardware-access compatibility driver

Version 0.7 adds an optional original x86-64 kernel module, `flash_vain_ro.ko`, built through DKMS when matching kernel headers are available. It exposes a fixed read-only per-CPU APERF/MPERF snapshot, plus Intel thermal-status values where applicable, through `/dev/flash-vain-ro`. Access requires `CAP_SYS_RAWIO`; the device has no write, ioctl or mmap operation and accepts no caller-supplied MSR address.

The installer configures DKMS auto-install for future kernels and creates `/etc/modules-load.d/flash-vain-ro.conf` only after a successful build, load and device-node check. If headers or a trusted module signature are missing, the optional module is skipped and the in-tree MSR/SPD and other Linux interfaces remain active. Secure Boot and module-signature enforcement are never weakened.

The clean-room compatibility layer is described in [FLASH Linux Hardware Access Compatibility](FLASH-LINUX-HARDWARE-ACCESS.md). It maps safe functionality to Linux APIs: CPU counters through the fixed driver, PCI identity through sysfs, and sensors through hwmon/thermal/powercap/IIO. Generic I/O-port access, physical-memory mapping, PCI config writes and MSR writes are deliberately not exposed. No WinRing0, InpOutx or WinIO source code is copied.

## Tests

From the repository root:

    python3 -m unittest discover -s tests -p 'test_flash_vain_viewer.py' -v

The parser tests use synthetic CPU, SMBIOS and memory examples; they do not claim to validate every motherboard's firmware or sensor wiring.

## Files

- flash_vain_viewer.py — Tkinter GUI and read-only data collection
- flash_vain_viewer_core.py — CPU/SMBIOS/SPD parsing and formatting
- flash_vain_viewer_advanced.py — HWiNFO/GPU-Z/CPU-Z-style extended read-only inventory
- flash_vain_viewer_root.py — fixed-action privileged helper
- flash_vain_hardware_access.py — clean-room Linux hardware access compatibility API
- flash_vain_safe_controls.py — validated CPUFreq and PCI runtime-PM controls
- drivers/flash-vain-ro/ — original fixed-allowlist read-only DKMS kernel module
- install-flash-vain-viewer.sh — Kali/Debian installer
- tests/test_flash_vain_viewer.py — parser regression tests
- tests/test_flash_vain_viewer_advanced.py — extended sensor/GPU/storage/access regression tests
- tests/test_flash_vain_kernel_driver.py — kernel driver build/permission/allow-list contract tests
- tests/test_flash_vain_safe_controls.py — bounded control validation and UI tests


## Extended kernel hardware inventory (v0.4)

The **Kernel Access** page adds read-only collection from documented Linux interfaces beyond the original CPU, SMBIOS, GPU, network, sensor and PCI pages. It reports CPU package/die/cluster/core topology and cpuidle counters; thermal zones, trip points and cooling devices; powercap/RAPL energy counters; block queue geometry; NVMe model and firmware metadata (serial identifiers are excluded); battery/power-supply telemetry; IIO sensor attributes; PMU event metadata; enumerated PCI/USB/I2C/SPI/platform/NVMe/SCSI/ATA/Thunderbolt devices; IOMMU group membership; NUMA locality; IRQ/softirq counters; pressure-stall metrics; kernel configuration/security restrictions; and DRM connector mode lists.

See [Linux Kernel Hardware Access](KERNEL-HARDWARE-ACCESS.md) for the documentation map and interface sources. Collectors use bounded, allow-listed reads. They do not write sysfs, map MMIO/DMA, program PMU counters, read EDID identity blocks, run arbitrary bus transactions, or scrape debugfs. Missing attributes remain unavailable instead of being inferred.
