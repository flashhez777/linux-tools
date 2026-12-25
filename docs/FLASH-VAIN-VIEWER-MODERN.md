# FLASH VAIN Viewer — Modern Hardware Explorer

The default desktop launcher now opens the modern VAIN hardware explorer. The original
report-based frontend remains in flash_vain_viewer.py as a fallback and shares the
same collectors, privileged helper, PolicyKit actions and export formats.

## Inventory coverage

The application aggregates read-only information exposed by Linux:

- **Processor:** model and feature flags, CPUID/lscpu output, logical CPU topology,
  cache hierarchy, CPUFreq policies, idle states, NUMA placement, PMU event metadata,
  interrupt/softirq counters and CPU/memory/I/O pressure.
- **Memory:** SMBIOS DIMM records, optional read-only SPD decoding, EDAC ECC counters,
  meminfo, NUMA nodes, huge pages and explicit reporting when live memory-controller
  timings are not exposed by the platform.
- **Graphics:** DRM device identity, vendor/device/subsystem IDs, VBIOS when exported,
  PCIe link capability and negotiated state, VRAM/GTT counters, GPU busy state,
  NVIDIA driver/clock/power/temperature/fan/VRAM telemetry and display connectors.
- **Sensors and power:** hwmon temperatures, fan RPM, voltage, current, power, energy,
  humidity and alarms; thermal zones/trip points/cooling devices; RAPL/powercap;
  power supplies/batteries; and IIO sensor channels.
- **Storage:** block-device identity and queue geometry, NVMe controller information,
  and approved, read-only SMART extended reports.
- **Connectivity and buses:** PCI devices and drivers, USB device descriptors and
  interface-driver bindings, HID and Linux input identities/capabilities, I2C, SPI,
  platform, VirtIO, NVMe, SCSI, ATA and Thunderbolt bus inventories, IOMMU groups,
  network driver/channel/ring/offload/EEE information and audio devices.
- **Platform and kernel:** SMBIOS/DMI, ACPI table names, kernel config options,
  loaded telemetry modules, kernel lockdown and capabilities, vulnerability status,
  interrupts, softirqs and firmware-facing interfaces exported by sysfs.

The dashboard provides searchable hierarchical fields, a detail inspector, summary
cards, live sysfs sampling, rolling sensor-history plots with min/average/max summaries,
kernel-driver catalogue pages, category navigation and JSON/CSV/HTML/text export.
Live sampling is bounded to cheap read-only hwmon, thermal, power-supply and CPU
frequency interfaces; a full hardware scan does not run every few seconds.

## Access model

The main GUI runs as the desktop user and performs no privileged action at startup.
The Deep Probe and Load Telemetry Driver actions request PolicyKit approval only after
the user explicitly selects them. A fixed wrapper executable is associated with a
scoped PolicyKit action; the helper accepts only exact allow-listed arguments. Deep Probe
requests fixed, read-only privileged inventory (SMBIOS, sanitized lshw,
PCI/USB probes, optional SPD, allow-listed MSR telemetry and SMART reads). The
optional flash_vain_ro kernel module remains a fixed allow-list read-only provider.

The Safe Controls page exposes only validated CPUFreq governor/range changes and
PCI runtime-PM auto/on settings through fixed helper actions. Inventory code
does not write sysfs attributes.

## Hardware-access limits

"Read everything" is not a universal Linux permission or ABI. The viewer reports
what the running kernel, device drivers, firmware and installed utilities expose.
Unsupported or restricted fields are shown as unavailable rather than guessed.
Some firmware tables, SPD EEPROMs, GPU telemetry, SMART data, memory-controller
timings and sensor channels are not exposed on every machine.

The application intentionally does not clone proprietary binaries, names, UI assets or
reverse-engineered private interfaces from HWiNFO or AIDA64. It builds an original,
Linux-native feature set with comparable hardware inventory, live monitoring, sensor
history, driver binding visibility and reports. The term `entimigs` could not be
reliably identified as a hardware-monitoring product name.

The application intentionally does not create a generic kernel backdoor or provide
arbitrary MSR writes, port I/O, /dev/mem, unrestricted physical-memory mapping,
raw PCI configuration writes, SMBus register pokes or firmware writes. Those
operations bypass kernel driver ownership and can corrupt or destabilize a device.
Device-specific controls must use a supported Linux driver interface and a bounded,
documented ABI.

## Install / update

Run the repository installer from Kali/Debian. The installer downloads all files
from one FLASH_VAIN_VIEWER_REF, compiles the Python modules, installs the
PolicyKit helper and keeps the optional read-only kernel module separate.
