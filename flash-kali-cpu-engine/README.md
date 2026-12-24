# FLASH CPU Engine 1.0.0

Capability-aware CPU discovery and reversible tuning for Kali Linux and other Linux distributions. Supports Intel hybrid CPUs, AMD CPPC/Zen systems, Threadripper/EPYC topology, and generic CPUFreq systems when the kernel exposes the relevant interfaces.

## Install

sudo bash install-flash-cpu-engine.sh

## Commands

    flash-cpu-engine detect
    flash-cpu-engine turbo status
    sudo flash-cpu-engine turbo enable
    sudo flash-cpu-engine profile gaming
    sudo flash-cpu-engine profile throughput
    sudo flash-cpu-engine smt on
    flash-cpu-engine placement performance
    sudo flash-cpu-engine task-profile PID gaming
    sudo flash-cpu-engine task-restore
    sudo flash-cpu-engine restore

Profiles: performance, gaming, creator, balanced, efficiency, throughput, latency.

## Implemented

- CPU vendor/model/family, microcode and feature flags.
- Per-logical-CPU package/die/core topology, hybrid core type, capacity, SMT siblings and NUMA mapping.
- CPUFreq driver/governor/frequency/EPP and AMD P-state policy attributes.
- Intel HWP/HWP-EPP/HFI and Intel P-state detection.
- AMD CPPC, preferred-core ranking and boost interface detection.
- Reversible boost permission through generic CPUFreq, Intel no_turbo, or per-CPU boost ABI.
- Reversible EPP/governor profiles and explicit SMT control.
- Performance/efficiency placement previews and identity-aware per-thread affinity.
- Read-only thermal-zone and powercap telemetry.

## Hardware boundaries

Turbo Boost 2.0, Turbo Boost Max 3.0, Precision Boost 2 and PBO are not interchangeable software toggles. FLASH can permit boost through a documented kernel interface; firmware independently chooses actual clocks within thermal, current, voltage and power limits. Intel favored-core behavior and AMD CPPC preferred-core ranking remain under kernel scheduler control.

PBO limits, Curve Optimizer, voltage, memory timings, fabric clocks and proprietary SMU controls do not have a universal writable Linux ABI. They are reported as firmware-controlled or unavailable and are not written. No raw MSR, PCI configuration, SMU mailbox, /dev/mem, undocumented MMIO, or unrestricted custom kernel driver is used.

## Rollback

Root is required for policy changes. Original sysfs values are saved in /var/lib/flash-cpu-engine/original-state.json; thread affinity has a separate identity-checked snapshot. restore returns FLASH-managed sysfs values. task-restore restores a thread only if its PID/TID identity still matches and another manager has not changed its affinity.

Validated with synthetic sysfs fixtures. Not physically validated on every CPU, motherboard, firmware or Kali installation. Unsupported controls are skipped rather than emulated.
