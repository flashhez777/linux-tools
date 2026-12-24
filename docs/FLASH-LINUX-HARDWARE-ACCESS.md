# FLASH Linux Hardware Access Compatibility Layer

**Status:** independent Linux implementation; read-only driver subset  
**Driver:** `flash_vain_ro.ko`  
**DKMS package:** `flash-vain-ro` version `1.0.0`  
**Architecture:** x86-64  
**Device:** `/dev/flash-vain-ro`

## Scope

This project does not transplant Windows kernel code or claim binary/API compatibility with WinRing0, InpOutx or WinIO. Those projects target Windows kernel interfaces. Linux has its own driver model, ownership rules, bus subsystems and device interfaces, so the correct implementation is Linux-native.

This is a clean-room implementation with a deliberately restricted read-only surface. The optional module exposes one fixed per-CPU telemetry snapshot; it accepts no user-supplied MSR address, PCI address, I/O-port number, physical address or arbitrary command.

## API mapping

| Windows capability family | FLASH Linux implementation | Policy |
|---|---|---|
| CPU identification / CPUID | `/proc/cpuinfo`, `lscpu`, CPU topology and the kernel's CPUID data | Read-only |
| WinRing0 MSR read | `/dev/flash-vain-ro` fixed APERF/MPERF allow-list; Intel thermal status where applicable | Read-only, fixed addresses only |
| WinRing0 MSR write | No equivalent in this diagnostic API | Not provided |
| WinRing0 PCI inventory | `/sys/bus/pci/devices`, PCI sysfs identity, driver binding, link state and `lspci` | Read-only, no raw config-space API |
| WinRing0 PCI config write | No equivalent in this diagnostic API | Not provided |
| InpOutx / WinIO port I/O | Use the Linux driver for the actual UART, parallel port, GPIO, LPC or other device | No generic port API |
| WinIO physical-memory mapping | Use a device-specific Linux driver and its managed resource interface | No arbitrary physical mapping |
| WinIO MMIO access | Device-specific `pci_iomap` / managed resource handling belongs in the relevant device driver | Not provided by this generic layer |
| Hardware monitoring | hwmon, thermal, powercap/RAPL, IIO, EDAC, power-supply and NVMEM interfaces | Read-only |
| Memory SPD | `ee1004`, `spd5118`, `at24`, `eeprom` where available, plus `decode-dimms` | Read-only |

The application-facing adapter is `flash_vain_hardware_access.py`. It offers:

- `capability_manifest()` — machine-readable supported/unsupported interface list.
- `read_driver_snapshot()` — bounded parser for the fixed device report.
- `FlashHardwareAccess.cpu_telemetry()` — the optional kernel-driver snapshot.
- `FlashHardwareAccess.pci_inventory()` — read-only PCI sysfs inventory.

There is intentionally no `read_msr(address)`, `write_msr(address)`, `inb()`, `outb()`, `map_physical_memory()` or generic PCI configuration-write method.

## Kernel driver implementation

The source is in `drivers/flash-vain-ro/`:

- `flash_vain_ro.c` — Linux misc-device driver.
- `Makefile` — out-of-tree kernel build.
- `dkms.conf` — DKMS package metadata with `AUTOINSTALL=yes`.

The module:

1. Checks the CPU's MSR feature bit using CPUID.
2. Determines Intel/AMD vendor and CPU family/model for reporting.
3. Registers the root-only `/dev/flash-vain-ro` character device.
4. Requires `CAP_SYS_RAWIO` at open time.
5. Reads only compiled-in APERF/MPERF MSR addresses on online logical CPUs; Intel systems also get a best-effort thermal-status read.
6. Uses the kernel's exception-safe MSR accessor and CPU-targeted callback to sample the selected logical CPU.
7. Emits a bounded line-oriented text report using `seq_file`.

The file operations contain `open`, `read`, `llseek` and `release` only. There is no write, ioctl or mmap operation. The driver is not a universal MSR browser and cannot be instructed to read a caller-selected address.

### Report format

Example shape (values are illustrative):

```text
format=flash-vain-ro/1.0.0
vendor=GenuineIntel family=6 model=183 stepping=1
registers=allowlisted_read_only
cpu=0 aperf=0x0000000000001000 mperf=0x0000000000000800 thermal_status=0x0000000088000000
cpu=1 aperf=0x0000000000001100 mperf=0x0000000000000900 thermal_status=unavailable(-5)
access=read_only
```

The values are raw counter/status values, not normalized MHz or degrees Celsius. The existing Viewer uses other kernel interfaces and vendor-specific decoding when available. An unavailable register is reported as unavailable; the module does not guess values.

## Automatic installation and loading

The Kali installer handles the optional build:

1. Installs `dkms` and `build-essential` if available.
2. Checks for headers matching `uname -r` and attempts to install the exact matching headers when the package exists.
3. Installs source under `/usr/src/flash-vain-ro-1.0.0`.
4. Runs DKMS add/build/install for the running kernel.
5. Runs `depmod`, attempts `modprobe flash_vain_ro`, and verifies that `/dev/flash-vain-ro` exists.
6. Writes `/etc/modules-load.d/flash-vain-ro.conf` only after the module loaded successfully.

DKMS `AUTOINSTALL=yes` rebuilds the module for later kernels when matching headers are installed. The modules-load file requests it at boot. The privileged Viewer helper also tries to load the fixed module by its fixed module name if it is installed but not yet loaded.

If matching headers are missing or the module cannot be built/loaded, the Viewer continues with the in-tree `msr`, SPD, hwmon, thermal, PCI and other subsystem interfaces. The optional device is shown as unavailable.

### Secure Boot

The installer does not disable Secure Boot, set test-signing, change kernel command-line enforcement, or accept an unknown signing key. If the running kernel rejects the DKMS module because its signature is not trusted, the installer does not add it to the module auto-load file. Existing in-tree kernel drivers and sysfs inventory remain available.

A user-controlled Machine Owner Key may be used only through the distribution's normal module-signing and enrollment process. Successful local compilation alone does not mean that the kernel will trust the module.

## Build and inspect manually

After installing the matching headers:

```bash
sudo apt install dkms build-essential linux-headers-$(uname -r)
sudo dkms status -m flash-vain-ro -v 1.0.0
modinfo flash_vain_ro
ls -l /dev/flash-vain-ro
sudo cat /dev/flash-vain-ro
cat /etc/modules-load.d/flash-vain-ro.conf
```

The normal installer performs the build and load checks automatically. Do not use `insmod` on a module built for another kernel release.

## Source and licensing notes

No WinRing0, InpOutx or WinIO source file is copied into this repository.

- The original OpenLibSys WinRing0 source advertises a modified BSD license; the GermanAizek WinRing0 repository identifies its license as GPL-3.0. Those are distinct source trees and must not be treated as having one interchangeable license.
- Highresolution Enterprises describes InpOut32/InpOutx64 as legacy and no longer actively supported. A NuGet package listing for InpOut32 1.5.0.1 states MIT; that package entry is not blanket permission for every historical source archive or third-party fork.
- The WinIO fork's README says it is strictly copyrighted and directs users to the original license. This repository does not copy or derive from its code.

The new kernel module is original FLASH code marked `GPL-2.0-only`. It uses Linux kernel interfaces rather than emulating Windows driver loading, Windows device objects or Windows IOCTL layouts.

## Bounded hardware controls in FLASH VAIN Viewer 0.8

The GUI adds a **Safe Controls** page. It provides actual write operations through standard Linux subsystem interfaces, without implementing the four unrestricted raw mechanisms.

### CPUFreq policy controls (replacement for common CPU performance MSR tuning)

Interface: `/sys/devices/system/cpu/cpufreq/policyN/`

The user can change:
- Governor, but only to a value listed in `scaling_available_governors`.
- Minimum frequency, but only inside `cpuinfo_min_freq..cpuinfo_max_freq`.
- Maximum frequency, but only inside the same kernel-reported hardware bounds.
- The requested minimum must not exceed the requested maximum.

Values are in kHz. The change applies to the selected policy in the current boot session. The helper validates the policy ID, reads original values, orders min/max writes to keep the intermediate range valid, verifies the final state and attempts a rollback if the kernel rejects a write. CPUFreq governors and policy limits are kernel-managed interfaces, not direct writes to arbitrary MSRs.

### PCI runtime power management (replacement for a narrow class of PCI power-state changes)

Interface: `/sys/bus/pci/devices/<BDF>/power/control`

The user can set only:
- `auto`: allow the bound kernel driver to use runtime power management.
- `on`: keep runtime power management disabled for that device.

The BDF must match a discovered PCI function, and the attribute must exist. The helper verifies the value after writing and attempts to restore the previous value if verification fails. This does not write PCI configuration space, alter BARs, detach the driver, reset the device or map resources.

### Device I/O alternatives

Generic I/O-port reads/writes are not implemented. Use the actual Linux subsystem for the hardware:
- serial/UART: `/dev/ttyS*` or the bound serial driver;
- GPIO: the GPIO character-device API, when GPIO is the correct interface;
- PWM, I2C/SMBus, SPI, 1-Wire and similar functions: their dedicated Linux subsystems and device drivers.

The GPIO kernel documentation specifically cautions against bypassing an existing proper kernel driver with userspace bit-banging. See the [GPIO character-device API](https://docs.kernel.org/userspace-api/gpio/chardev.html).

### Device memory alternatives

No generic physical-memory or MMIO mapping is exposed. Device memory remains owned by the relevant Linux driver, which requests and maps only the resources associated with its device. Use a device-specific driver ABI or a documented subsystem interface rather than mapping arbitrary physical addresses. See [How To Write Linux PCI Drivers](https://docs.kernel.org/PCI/pci.html).

### Authorization and persistence

All writes are fixed helper actions invoked through PolicyKit. The GUI itself remains unprivileged. The controls are not applied automatically and are not written into boot configuration; the selected CPUFreq and PCI runtime-PM state is a live kernel setting for the current session. Reboot and driver policy may reset it.

## Important boundaries

The telemetry driver is not a generic hardware-access framework. It does not provide direct port I/O, arbitrary PCI configuration access, raw physical memory/MMIO mapping, firmware writes, SPD writes, voltage/clock register writes, arbitrary register input or a generic kernel backdoor. The Viewer provides only the bounded CPUFreq and PCI runtime-PM settings described above. Other device controls require a separate device-specific Linux driver and documented ABI with ownership, bounds checks, safe-state behavior and independent tests.
