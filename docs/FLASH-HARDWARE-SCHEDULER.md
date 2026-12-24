# FLASH Hardware-Aware Scheduler

FLASH Hardware Scheduler is an opt-in Linux process-placement tool for Kali/Debian. It complements the existing CPU performance tuner; it does not replace the Linux kernel scheduler.

## Hardware discovery

The inventory reads the running kernel's exposed data rather than attempting to infer unsupported hardware:

- Intel and AMD CPU vendor/model/family/stepping/microcode, online CPUs, SMT siblings, hybrid CPU capacity and Intel Core/Atom CPU-type groups when available.
- CPU instruction features exposed in /proc/cpuinfo: SSE, AVX/AVX10, AVX2, AVX-512 subsets, VNNI, AMX, ARM NEON/SVE/SVE2/SME and other listed features. FLASH retains the complete raw kernel flag set (including extensions unknown to its curated vector-tier labels) and exports it to workloads.
- AMD P-State preferred-core enablement and per-core ranking, plus Intel ITMT status, where the kernel exposes them. These remain kernel scheduler inputs; FLASH reads rather than replaces them.
- Intel NPU (intel_vpu) and Intel GNA (intel_gna/gna driver plus exposed PCI device node), AMD XDNA NPU (amdxdna), AMD ROCm KFD, Intel/AMD/NVIDIA GPU-compute device indicators, Coral Edge TPU and TPU runtime-library indicators. GNA is detected only if a driver is actually bound; it may require a platform-specific or out-of-tree driver.
- Linux cpuidle states, per-CPU idle/iowait/IRQ/softirq counters, hard-IRQ/softirq counters, IRQ affinity, and IRQ NUMA-node locality.

A detected runtime library is not proof that a physical accelerator is attached. NPU/TPU discovery is metadata-only. The vendor driver/runtime owns device queues, memory placement, synchronization and inference dispatch; there is no generic Linux userspace API that lets FLASH globally schedule every vendor's accelerator queue.

## CPU profiles

| Profile | CPU placement | Priority behavior |
|---|---|---|
| balanced | All CPUs in the caller's existing cpuset | Preserve normal scheduling |
| interactive | Kernel-reported performance cores, or AMD preferred-core-ranked cores where available | Normal non-real-time scheduling |
| compute | All allowed CPUs | Spread OpenMP/BLAS worker hints |
| background | Efficiency cluster when exposed, otherwise all allowed CPUs | Nice 10 and best-effort idle I/O priority |
| ai | All allowed CPUs for CPU preprocessing/postprocessing | Export detected accelerator metadata; runtime owns accelerator queues |
| idle | All allowed CPUs | Linux SCHED_IDLE for the launched workload; idle I/O priority where available |

Every CPU mask is intersected with the process's existing affinity/cpuset. FLASH never expands container or administrator restrictions. Existing application thread-count environment variables are preserved.

Optional uclamp values use the per-task Linux sched_setattr() interface (range 0–1024). They are not applied unless explicitly requested. Unsupported kernels return a warning rather than falling back to global scheduler changes.

## System, idle and the Windows comparison

The read-only `system status` view separates user, nice, kernel/system, idle, iowait, hard-IRQ and softirq CPU-time percentages; it also groups per-CPU idle and C-state data, hardware IRQ/softirq counters, and recognized kernel-thread groups such as `ksoftirqd`, threaded IRQ handlers, `kworker`, RCU, migration and watchdog threads. It is a diagnostic inventory: FLASH does not change the scheduling class or affinity of these kernel-managed threads.

Windows' System Idle Process is a task-manager accounting representation of unused CPU capacity. Linux does not expose a normal user process with that role. Its per-CPU idle task enters the kernel idle loop when no runnable task is available. The System / System Interrupts / System Idle Process names in the report are analogies, not real Linux process identities.

`flash-hardware-scheduler idle` reports per-CPU and aggregate idle, iowait, hard-IRQ and softirq percentages from `/proc/stat`, plus exposed cpuidle C-state names, latency, residency and counters. It is read-only. `run --profile idle` is different: it launches a selected user workload with Linux `SCHED_IDLE` so normal runnable work takes precedence. It cannot change the kernel's idle threads or force hardware C-state selection.

## Interrupts

- interrupts status reads /proc/interrupts, /proc/softirqs, IRQ affinity and NUMA metadata.
- interrupts plan previews a round-robin CPU-affinity map, favoring a device's local NUMA node when that information is exposed.
- interrupts apply is an explicit root-only operation. It refuses to compete with an active irqbalance service/process, saves original values first, verifies writes, and records FLASH ownership in /var/lib/flash-hardware-scheduler/irq-affinity.json.
- interrupts restore restores only affinities that still equal FLASH's recorded value. An administrator's later change is preserved.

Some MSI-X/device-managed/kernel-managed IRQs do not permit userspace affinity writes. The kernel may reject these writes; FLASH skips/reports them. irqbalance should normally remain the owner. The proposed one-CPU-per-IRQ mapping is a starting point, not a universal optimum; inspect the plan and workload before applying it.

## DWM user service

The optional flash-hardware-scheduler-dwm.service runs in the logged-in user session. It watches only dwm processes owned by that UID and applies the interactive CPU mask to their threads, intersected with each thread's current allowed mask. It does not change other users' processes, arbitrary desktop applications, Picom, global scheduler policy, or real-time priority. If DWM is not running, it waits and retries.

## Install

~~~~bash
curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-hardware-scheduler.sh -o /tmp/install-flash-hardware-scheduler.sh && sudo bash /tmp/install-flash-hardware-scheduler.sh
~~~~

## Inspect and run

~~~~bash
flash-hardware-scheduler hardware
flash-hardware-scheduler plan --profile interactive
flash-hardware-scheduler plan --profile ai
flash-hardware-scheduler system status
flash-hardware-scheduler idle
flash-hardware-scheduler interrupts status
flash-hardware-scheduler interrupts plan

# Start an application under a process-local profile:
flash-hardware-scheduler run --profile compute -- python3 workload.py
flash-hardware-scheduler run --profile idle -- ./maintenance-task

# Optional DWM watcher:
systemctl --user enable --now flash-hardware-scheduler-dwm.service

# Apply IRQ affinity only after reviewing the plan:
sudo flash-hardware-scheduler interrupts apply
sudo flash-hardware-scheduler interrupts restore
~~~~

## Uninstall

~~~~bash
curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/uninstall-flash-hardware-scheduler.sh -o /tmp/uninstall-flash-hardware-scheduler.sh && sudo bash /tmp/uninstall-flash-hardware-scheduler.sh
~~~~

The scheduler does not set real-time priorities, write global kernel scheduler tunables, load an unreviewed kernel module, disable thermal/current protections, change CPU voltage or firmware power limits, overclock, fabricate core/ISA/accelerator capabilities, or force NPU/TPU execution.
