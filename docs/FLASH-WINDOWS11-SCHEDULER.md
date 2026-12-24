# FLASH Windows 11-Inspired QoS Scheduler

FLASH exposes a Linux-native translation of Windows 11's workload Quality of Service (QoS) concepts. It does **not** install or emulate the Windows kernel scheduler. The Linux kernel remains the only scheduler and the owner of hardware feedback, core selection, preemption, power management and thermal limits.

## Windows-to-Linux policy map

| Windows concept | FLASH role | Linux implementation |
|---|---|---|
| High QoS / foreground | `high` | Prefer kernel-reported performance CPUs or AMD preferred-core-ranked CPUs; request UCLAMP_MIN 768/1024 |
| Game workload | `game` | Same performance-class placement, UCLAMP_MIN 640/1024; no real-time scheduling |
| Multimedia | `multimedia` | Performance/preferred CPUs, UCLAMP_MIN 512/1024; normal Linux scheduling class retained |
| Medium QoS | `medium` | All CPUs in the caller's existing cpuset; leave utilization clamps at kernel defaults |
| Low QoS / background | `low` | Prefer exposed efficiency CPUs, otherwise all permitted CPUs; nice 10, idle I/O priority, UCLAMP_MAX 512/1024 |
| Utility / EcoQoS-like work | `utility` | Prefer exposed efficiency CPUs, otherwise all permitted CPUs; nice 10, idle I/O priority, UCLAMP_MAX 256/1024 |

The clamp values are performance hints, not a linear frequency scale or a guarantee of any clock rate. A kernel may reject UCLAMP requests if the required scheduler support is unavailable. CPU masks are intersected with the process's existing allowed CPU set and never expand container or administrator restrictions.

## Hardware feedback and scheduler ownership

- Intel HFI / Thread Director capability is reported when the running kernel exposes the `hfi` CPU feature flag. Intel ITMT status is read from the kernel's exported status path when available. The kernel consumes and acts on these hints; FLASH does not read or write HFI MSRs or the HFI table.
- AMD P-State preferred-core enablement and ranking are read from exposed CPUFreq policy attributes. Firmware may update preferred-core rankings as platform conditions change; the Linux driver and scheduler remain responsible for applying them.
- CPU-capacity and P/E/LP-E topology are discovered from sysfs. When topology is homogeneous or unavailable, a role falls back to all CPUs allowed to that process. FLASH does not fabricate efficiency cores.
- QoS roles use ordinary Linux scheduling. No FIFO/RR real-time policy, kernel-module replacement, raw MSR write, SMU mailbox, arbitrary MMIO or thermal/current protection bypass is used.

## Commands

Inspect actual kernel support and the role definitions:

```bash
flash-performance-tuner windows11 status
flash-performance-tuner windows11 plan --role game
flash-performance-tuner windows11 plan --role utility
```

Launch a workload with the selected role. The application inherits the CPU mask and any accepted utilization-clamp hints:

```bash
flash-performance-tuner windows11 run --role game -- steam
flash-performance-tuner windows11 run --role multimedia -- ardour
flash-performance-tuner windows11 run --role high -- firefox
flash-performance-tuner windows11 run --role utility -- updatedb
```

The same commands are available through the Kali umbrella CLI:

```bash
flash-kali-system-tuner windows11 status
flash-kali-system-tuner windows11 plan --role game
flash-kali-system-tuner windows11 run --role game -- steam
```

The combined Process Director also starts with conservative exact-name process rules for games, desktop/compositor, browsers, multimedia and background maintenance. It applies reversible affinity/nice hints to the logged-in user's matching threads. This is automatic workload classification, not a dynamic Windows foreground-window heuristic; per-launch roles above provide explicit foreground/game/multimedia QoS. Existing customized process rules are preserved.

## References

- Microsoft, [Quality of Service](https://learn.microsoft.com/en-us/windows/win32/procthread/quality-of-service)
- Microsoft, [SetThreadInformation and EcoQoS](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-setthreadinformation)
- Linux kernel, [Intel Hardware Feedback Interface](https://github.com/torvalds/linux/blob/master/Documentation/arch/x86/intel-hfi.rst)
- Linux kernel, [Utilization Clamping](https://docs.kernel.org/scheduler/sched-util-clamp.html)
- Linux kernel, [Intel P-State](https://docs.kernel.org/admin-guide/pm/intel_pstate.html)
- Linux kernel, [AMD P-State / CPPC preferred cores](https://docs.kernel.org/admin-guide/pm/amd-pstate.html)

## Verification boundary

Unit tests use synthetic CPU topology and mocked scheduler interfaces. A real device's available HFI/ITMT/CPPC data, uclamp support, firmware policy and performance must be checked on that device. A successful role launch proves only that the requested Linux interfaces accepted the hints; it does not prove a benchmark improvement.
