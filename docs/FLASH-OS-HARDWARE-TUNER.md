# FLASH OS Hardware Tuner

**Version:** 1.0.0  
**Scope:** system-wide Linux host inventory and reversible block-I/O policy  
**Platforms:** Kali, Debian and Ubuntu family systems with systemd  
**Privilege model:** unprivileged read-only inventory; fixed root-owned write actions

## Purpose

FLASH OS Hardware Tuner is the privileged control plane for the existing FLASH CPU Engine, Adaptive CPU/Memory Tuner, Hardware Scheduler, Process Director and Kali device-power tuner. It supplies a consolidated view of the host and a separate, persistent storage I/O profile. It does not create a second CPU power manager or compete with the owners already installed.

The controller inventories CPU identity and topology, CPUFreq policies and boost-state attributes; RAM, swap and Linux PSI pressure; whole block devices and kernel I/O schedulers; DRM GPUs; PCI functions and drivers; network interfaces; thermal zones and powercap/RAPL domains; kernel release, boot command line, cgroup v2 controllers, lockdown/IOMMU indicators and selected loaded modules; and existing FLASH service activity.

Unavailable interfaces are reported as unavailable. The tool does not guess capabilities from a product name.

## Installation

Run as your normal logged-in user, not as root:

\`\`\`bash
curl -fsSL --retry 3 --proto '=https' --tlsv1.2 \\
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-os-hardware-tuner.sh | bash
\`\`\`

The installer validates the downloaded Python identity, Python syntax, command-line parser and systemd unit before installing. It installs the controller root-owned under /usr/local/lib/flash-os-hardware-tuner/, the command under /usr/local/sbin/, and a root-owned systemd oneshot service. A user command shim is also placed in ~/.local/bin/.

Installation enables the boot reconciliation service but **does not select or apply a tuning profile**. This prevents a generic package install from silently changing storage behavior. Choose and inspect a profile explicitly.

## Commands

\`\`\`bash
# Full read-only inventory
flash-os-hardware-tuner status

# Privilege/capability report (does not grant capabilities)
flash-os-hardware-tuner capabilities

# Preview a kernel-advertised storage plan
flash-os-hardware-tuner plan --profile gaming
flash-os-hardware-tuner plan --profile low-latency
flash-os-hardware-tuner plan --profile throughput

# Explicitly apply and persist a profile for boot-time reconciliation
flash-os-hardware-tuner apply --profile gaming

# Restore the original values saved before FLASH changed them
flash-os-hardware-tuner restore

# Inspect boot reconciliation
systemctl status flash-os-hardware-tuner.service
journalctl -u flash-os-hardware-tuner.service -b --no-pager
\`\`\`

Profiles are balanced, gaming, low-latency, throughput and efficiency. Balanced and efficiency intentionally do not modify block queues. Gaming and low-latency profiles select a scheduler only from each device's current kernel-advertised list and request bounded read-ahead values. Throughput uses larger bounded read-ahead. For rotational devices, scheduler selection prefers mq-deadline, bfq or deadline only when available. For non-rotational devices it prefers the kernel-exposed none option, then available alternatives. When rotational state is unknown, it does not assume the device is NVMe and prefers a broadly supported scheduler.

These are workload hints, not performance guarantees. The actual best scheduler and read-ahead value depend on the storage device, workload, kernel and driver. Benchmark changes with the workload you actually use.

## Privileged and kernel access model

The installed controller executes its fixed write actions as root through sudo; the systemd reconciliation unit runs as root at boot with ReadWritePaths limited to /sys/block, /sys/devices and /var/lib/flash-os-hardware-tuner. Root access is an authorization boundary, not permission to bypass Linux's driver ownership model.

Writes are restricted to two documented block queue attributes:

- /sys/block/<whole-device>/queue/scheduler — a scheduler must be present in that device's current advertised choices.
- /sys/block/<whole-device>/queue/read_ahead_kb — target and restoration values must be within 4–4096 KiB.

The path must resolve inside /sys; partitions and pseudo devices are excluded. The controller does not use a shell to perform sysfs writes. It reads back each accepted change and reports kernel/driver rejection.

Original values are journaled before a write in /var/lib/flash-os-hardware-tuner/state.json (root-only). The selected profile is persisted separately in /var/lib/flash-os-hardware-tuner/profile.json. At boot, systemd applies only a saved, validated profile. Restoration changes a value only when its current value still equals the last value FLASH wrote; externally modified, missing or unsupported controls remain untouched and are reported as conflicts.

## Ownership boundaries

To prevent competing policy managers, this component does not write CPUFreq/EPP/turbo, VM swappiness or dirty-page settings, process affinity/uclamp/priority, PCI or USB runtime power, SATA link state, Ethernet EEE, GPU clocks or power limits. Those are already managed (where supported) by the existing FLASH Adaptive Performance Tuner, CPU Engine, Hardware Scheduler, Process Director and Kali System Tuner. Their own journals and rollback paths remain authoritative.

GPU, thermal and powercap/RAPL, network, PCI, kernel, cgroup and CPU controls are inventoried here. Write support is not inferred just because a sysfs file exists: vendor-specific GPU controls, thermal trip points, firmware settings and power limits remain with their actual Linux driver interfaces and device-specific tools.

## What “kernel access” does and does not mean

This is a root-privileged userspace controller of Linux kernel interfaces. It does not patch the kernel, install an unrestricted driver, disable Secure Boot, change boot parameters, load arbitrary modules or bypass kernel lockdown.

It intentionally does not expose arbitrary MSR reads/writes, raw PCI configuration writes, port I/O, arbitrary physical-memory/MMIO mapping, kernel-memory writes or AMD SMU mailbox commands. Those operations are not necessary for full OS inventory and can corrupt hardware state or compromise the running kernel. The repository's optional flash_vain_ro.ko remains a separate fixed-allowlist, read-only telemetry driver; it is not converted into a generic raw-access driver by this tuner.

For bounded CPUFreq and PCI runtime-PM controls in the VAIN Viewer, see FLASH Linux Hardware Access (docs/FLASH-LINUX-HARDWARE-ACCESS.md). For CPU-specific policy and capability mapping, see the FLASH CPU Engine README.

## Rollback and uninstall

Restore the profile before uninstalling:

\`\`\`bash
flash-os-hardware-tuner restore
\`\`\`

Uninstall through the same verified installer:

\`\`\`bash
curl -fsSL --retry 3 --proto '=https' --tlsv1.2 \\
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-os-hardware-tuner.sh | bash -s -- --uninstall
\`\`\`

Uninstall disables the FLASH-marked service first and restores the journal. If the kernel rejects a restore or an external change is detected, the installer keeps the executable and journal so the operator can resolve the reported conflict. Custom service files without the FLASH identity marker are not replaced or removed.

## Validation notes

The repository test suite uses synthetic sysfs/procfs fixtures to verify inventory, scheduler selection, bounds, symlink rejection, privilege enforcement, journaling, external-change detection, profile switching and boot reconciliation. These tests do not represent a benchmark or physical-hardware validation. No performance gain is guaranteed.
