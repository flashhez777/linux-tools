# Linux Kernel Hardware Access: Interface Map and FLASH Implementation

**Scope:** a research-backed inventory of documented Linux interfaces useful to a hardware-monitoring application. The goal is broad, accurate observability—not a generic Ring-0 backdoor.

## 1. The Linux access model

Linux does not define one portable API that grants an application complete access to every register and device. The device model exposes selected kernel data through subsystem-specific interfaces: sysfs, procfs, ioctl/netlink APIs and subsystem tools. A bus driver enumerates devices; a functional driver owns the device and decides which telemetry or controls it exports.

Sysfs mirrors kernel device relationships, but its internal layout is not a stable kernel programming API. Userspace tools should use the most abstract subsystem API available, resolve symlinks correctly, read documented attributes and tolerate attributes disappearing between discovery and access.

Primary references:

- [Linux device model](https://docs.kernel.org/driver-api/driver-model/overview.html)
- [Rules for sysfs access](https://docs.kernel.org/admin-guide/sysfs-rules.html)
- [sysfs filesystem](https://docs.kernel.org/filesystems/sysfs.html)
- [Driver API index](https://docs.kernel.org/driver-api/index.html)
- [Kernel threat model](https://github.com/torvalds/linux/blob/master/Documentation/process/threat-model.rst)
- [Kernel self-protection](https://docs.kernel.org/security/self-protection.html)

## 2. Kernel interfaces mapped into FLASH

| Hardware family | Documented Linux interface | FLASH collection |
|---|---|---|
| CPU identity/topology | `/proc/cpuinfo`, `lscpu`, CPU topology sysfs | Vendor/family/model/stepping, logical CPUs, package/die/cluster/core relationships and sibling masks |
| CPU frequency | CPUFreq policy sysfs | Driver, governor, policy limits and reported frequency where available |
| CPU idle | CPUIdle per-CPU state sysfs | State names, descriptions, target residency, latency, usage and time counters |
| CPU cache | CPU cache sysfs | Levels, type, size, line size, associativity and sharing |
| MSR telemetry | Linux `msr` module plus `rdmsr` | Small vendor/family-gated read-only allow-list; no user-supplied address and no writes |
| PMU discovery | `/sys/bus/event_source/devices`, perf sysfs ABI | PMU names/types, CPU masks, advertised events and format metadata; no counters are started |
| Memory/DIMM | SMBIOS, SPD EEPROM drivers, NVMEM, `decode-dimms` | Firmware-reported module inventory and supported SPD data |
| Memory RAS | EDAC and RAS sysfs | Corrected/uncorrected errors and DIMM/channel labels when a matching driver exists |
| Sensor chips | hwmon sysfs and libsensors | Temperatures, fan speeds, voltage, power, current, humidity and labels supported by the bound driver |
| Thermal management | thermal-zone/cooling-device sysfs | Temperatures, trip points, hysteresis, policy, cooling-device type and state |
| Power/energy | powercap sysfs, including Intel RAPL | Energy counters, range, instantaneous power when available, and read-only constraint metadata |
| Batteries/AC/USB supplies | power_supply class sysfs | Status, charge/energy, current, voltage, capacity and temperature; serials are not read |
| Industrial sensors | IIO sysfs | Device names and allow-listed scalar channel/scale/frequency attributes |
| PCI / PCIe | PCI sysfs, `lspci`, lshw | Enumeration, IDs, driver binding and sanitized inventory |
| USB | USB device sysfs, `lsusb` | Enumeration and descriptors exposed by USB core |
| I2C / SMBus / SPI | Bound kernel bus drivers and their sysfs devices | Device/driver enumeration only; no raw bus scans or transactions |
| Storage/NVMe | `/sys/block`, block queue attributes, stable NVMe controller sysfs ABI | Capacity, block geometry, scheduler/queue limits/discard, controller model/firmware; serial values omitted |
| GPU / display | DRM sysfs, hwmon, vendor-supported telemetry tools | Driver-exposed utilization, VRAM and sensor data; connector status/mode lists, not EDID identities |
| Ethernet | netdev sysfs, ethtool and rtnetlink | Link, queues, driver features, rings, coalescing and available statistics |
| IOMMU | `/sys/kernel/iommu_groups` | Group and device membership; no DMA mapping or device detach |
| NUMA | `/sys/devices/system/node`, `numactl` | Node CPU lists, distance matrix, memory summary and hugepage counters |
| Interrupts | `/proc/interrupts`, `/proc/softirqs` | Per-logical-CPU counts and labels |
| Pressure stalls | `/proc/pressure/{cpu,memory,io}` | CPU, memory and I/O PSI averages/totals |
| ACPI / firmware | ACPI table names and SMBIOS/DMI | Firmware inventory and table availability; no arbitrary firmware writes |

Relevant primary documentation:

- [CPU frequency scaling](https://docs.kernel.org/admin-guide/pm/cpufreq.html)
- [CPU idle](https://docs.kernel.org/driver-api/pm/cpuidle.html)
- [Hardware monitoring sysfs](https://docs.kernel.org/hwmon/)
- [hwmon sysfs attribute rules](https://github.com/torvalds/linux/blob/master/Documentation/hwmon/sysfs-interface.rst)
- [Thermal sysfs ABI](https://docs.kernel.org/next/admin-guide/abi-testing-files.html)
- [Power capping framework](https://docs.kernel.org/power/powercap/powercap.html)
- [Power supply sysfs ABI](https://github.com/torvalds/linux/blob/master/Documentation/ABI/testing/sysfs-class-power)
- [IIO core and userspace interface](https://docs.kernel.org/driver-api/iio/core.html)
- [RAS / EDAC](https://docs.kernel.org/admin-guide/RAS/main.html)
- [PMU sysfs ABI](https://docs.kernel.org/admin-guide/abi-testing.html)
- [PCI sysfs access](https://docs.kernel.org/PCI/sysfs-pci.html)
- [PCI driver model](https://docs.kernel.org/PCI/pci.html)
- [I2C sysfs device model](https://docs.kernel.org/i2c/i2c-sysfs.html)
- [I2C / SMBus subsystem](https://docs.kernel.org/driver-api/i2c.html)
- [NVMEM subsystem](https://docs.kernel.org/driver-api/nvmem.html)
- [Stable sysfs ABI inventory](https://docs.kernel.org/admin-guide/abi-stable-files.html)
- [Network interface statistics](https://docs.kernel.org/networking/statistics.html)
- [ethtool netlink](https://docs.kernel.org/networking/ethtool-netlink.html)
- [Kernel lockdown](https://man7.org/linux/man-pages/man7/kernel_lockdown.7.html)
- [Kernel module signing](https://docs.kernel.org/admin-guide/module-signing.html)
- [perf security](https://docs.kernel.org/admin-guide/perf-security.html)

## 3. Added FLASH Kernel Access page

Version 0.4 adds a dedicated **Kernel Access** report and extends CPU topology reporting. The unprivileged snapshot reads:

- CPU package/die/cluster/core relationships and sibling lists, plus cpuidle state counters.
- Thermal-zone temperatures and available trip-point metadata, and cooling-device state.
- Powercap/RAPL energy counters and limit metadata without changing any constraint.
- Block-device capacity, logical/physical block sizes and queue geometry.
- NVMe controller model/firmware metadata while excluding serial-number attributes.
- Battery and other power-supply measurements.
- IIO sensor names and a strict allow-list of scalar channel attributes.
- PMU discovery metadata and advertised event encodings only.
- Enumerated PCI, USB, I2C, SPI, platform, VirtIO, NVMe, SCSI, ATA and Thunderbolt devices.
- IOMMU group membership, NUMA CPU/memory locality, IRQ/softirq counters and pressure-stall metrics.
- Kernel lockdown/taint/perf restrictions and selected kernel build configuration options.
- DRM display connector status and modes; EDID is not read to avoid exposing monitor identity/serial data.

The collectors use bounded reads, cap device/attribute counts, tolerate permission and driver errors, and omit serial-number attributes. PMU information is descriptive only: the viewer does not activate performance events or inspect other processes.

## 4. Access boundaries

These interfaces are intentionally excluded from the general inventory:

- **`/dev/mem`, `/dev/kmem`, physical-memory mapping and direct MMIO.** They bypass normal driver ownership and validation. Kernel lockdown explicitly restricts many direct kernel/device access paths.
- **Arbitrary MSR writes, PCI configuration writes, port I/O and raw register offsets.** Generic writes can hang, corrupt or permanently damage a system.
- **Unbound I2C/SMBus scanning, forced device instantiation and raw I2C transactions.** The kernel's adapter/client drivers own transactions. SPD reads use only EEPROM/NVMEM attributes exported by a bound, supported driver.
- **Generic firmware/UEFI variable writes, ACPI table mutation, flash/BIOS programming and SPD writes.** These are board/vendor-specific maintenance operations, not general telemetry.
- **Unrestricted debugfs scraping.** debugfs is for debugging and is not a stable userspace ABI.
- **Blind out-of-tree Ring-0 driver ports.** A Windows driver's register model, device ownership and licensing do not make it an appropriate Linux interface.

The application uses a narrow PolicyKit helper only for selected actions that genuinely require administrator rights. The main GUI remains unprivileged. Its helper accepts fixed action names, loads only named in-tree MSR/SPD modules when available, and performs a fixed allow-list of read-only probes. It does not accept a path, register address, command, byte offset or arbitrary ioctl from the GUI.

Kernel security documentation explains the kernel's protection boundary, lockdown and performance-counter access implications. A user's root privileges do not override firmware, Secure Boot lockdown, kernel configuration, driver support or device ownership.

## 5. Why some data remains unavailable

A missing attribute is not necessarily a missing driver or an application defect. Availability depends on:

1. Whether the hardware physically implements the feature.
2. Whether firmware describes the device to Linux.
3. Whether a matching driver exists in the running kernel and binds to the device.
4. Whether that driver exports the needed userspace ABI.
5. Whether the running kernel configuration, lockdown policy and permissions permit the read.
6. Whether the platform exposes the measurement at the requested granularity.

SPD contains a module's advertised profiles; it does not prove which timings the memory controller is currently applying. Live DRAM timing, PMIC and termination registers remain vendor/controller-specific. A userspace viewer cannot safely invent a universal decoder for them.

CPUFreq's `scaling_cur_freq` often represents the last requested operating point rather than a hardware-sampled instantaneous clock. The report therefore identifies source attributes and units instead of silently presenting every reported number as an exact physical measurement.

## 6. Future backend work

Additional hardware-specific support should be implemented as separately reviewed backends with:

- An exact vendor/device/family/stepping or PCI-ID match.
- Public register documentation or a maintained kernel ABI.
- Read-only probes first, with units, scope and validity conditions documented.
- Explicit timeout, bounds and failure handling.
- Fixture-based parser tests and hardware-specific integration tests.
- No raw I/O fallback when a device is not recognized.

The next useful extensions are optional, read-only drive-health tooling (smartmontools/nvme-cli), richer ethtool driver statistics, and platform-specific memory-controller backends only where public documentation and safe ownership boundaries exist.
